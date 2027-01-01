"""Email/password and Google OAuth authentication.

Sessions are stored server-side in SQLite and referenced by an HttpOnly
cookie. Behavior mirrors the Lucent app: 8-128 character passwords, email
verification and password reset links, optional Google OAuth, "remember me"
session lifetimes, sliding session refresh, and audit logging.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import re
import secrets
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from app.config import settings
from app.email import EmailDelivery, send_email

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
SESSION_COOKIE = "crx_session"
OAUTH_STATE_COOKIE = "crx_oauth_state"
OAUTH_MODE_COOKIE = "crx_oauth_mode"

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 64

_rate_lock = threading.Lock()
_rate_hits: dict[tuple[str, str], list[float]] = {}
_rate_last_cleanup = 0.0
_RATE_WINDOW_SECONDS = 60.0
_RATE_CLEANUP_INTERVAL_SECONDS = 300.0

_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    email_verified INTEGER NOT NULL DEFAULT 0,
    image TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    password_hash TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(provider_id, account_id)
);

CREATE INDEX IF NOT EXISTS idx_accounts_user_id ON accounts(user_id);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at INTEGER NOT NULL,
    remember INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);

CREATE TABLE IF NOT EXISTS auth_tokens (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_auth_tokens_user_id ON auth_tokens(user_id);

CREATE TABLE IF NOT EXISTS auth_audit (
    id TEXT PRIMARY KEY,
    user_id TEXT,
    event TEXT NOT NULL,
    email TEXT,
    ip_address TEXT,
    user_agent TEXT,
    detail TEXT,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_auth_audit_user_id ON auth_audit(user_id);
CREATE INDEX IF NOT EXISTS idx_auth_audit_event ON auth_audit(event);
"""


class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str
    remember: bool = True


class SignInRequest(BaseModel):
    email: str
    password: str
    remember: bool = True


class UpdateProfileRequest(BaseModel):
    name: str | None = None
    email: str | None = None
    current_password: str = ""


class ChangePasswordRequest(BaseModel):
    current_password: str = ""
    new_password: str


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    password: str


class DeleteAccountRequest(BaseModel):
    password: str | None = None
    confirm: bool = False
    confirm_email: str = ""


class _AccountLinkError(Exception):
    pass


def _db_path() -> Path:
    path = Path(settings.auth_db_path)
    return path if path.is_absolute() else BASE_DIR / path


@contextmanager
def _db() -> Iterator[sqlite3.Connection]:
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _ensure_column(
    conn: sqlite3.Connection, table: str, column: str, definition: str
) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")


def _init_db() -> None:
    with _db() as conn:
        conn.executescript(_SCHEMA)
        _ensure_column(conn, "sessions", "remember", "INTEGER NOT NULL DEFAULT 1")


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ttl_label(seconds: int) -> str:
    if seconds % 86400 == 0:
        days = seconds // 86400
        return f"{days} day{'s' if days != 1 else ''}"
    if seconds % 3600 == 0:
        hours = seconds // 3600
        return f"{hours} hour{'s' if hours != 1 else ''}"
    if seconds % 60 == 0:
        minutes = seconds // 60
        return f"{minutes} minute{'s' if minutes != 1 else ''}"
    return f"{seconds} seconds"


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=_SCRYPT_DKLEN,
    )
    return (
        f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}"
        f"${salt.hex()}${digest.hex()}"
    )


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, n, r, p, salt_hex, digest_hex = stored.split("$")
        if algorithm != "scrypt":
            return False
        digest = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(bytes.fromhex(digest_hex)),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest.hex(), digest_hex)


def _normalize_name(name: str) -> str:
    value = " ".join(name.split())
    if not value:
        raise HTTPException(status_code=400, detail="Enter your name.")
    if len(value) > 80:
        raise HTTPException(status_code=400, detail="Name must be 80 characters or fewer.")
    return value


def _normalize_email(email: str) -> str:
    value = email.strip().lower()
    if len(value) > 254 or not _EMAIL_RE.match(value):
        raise HTTPException(status_code=400, detail="Enter a valid email address.")
    return value


def _validate_password(password: str) -> None:
    if len(password) < 8:
        raise HTTPException(
            status_code=400, detail="Password must be at least 8 characters."
        )
    if len(password) > 128:
        raise HTTPException(
            status_code=400, detail="Password must be 128 characters or fewer."
        )


def _audit(
    event: str,
    request: Request | None = None,
    *,
    user_id: str | None = None,
    email: str | None = None,
    detail: str | None = None,
) -> None:
    ip = request.client.host if request and request.client else None
    user_agent = (
        request.headers.get("user-agent", "")[:500] if request is not None else None
    )
    try:
        with _db() as conn:
            conn.execute(
                """
                INSERT INTO auth_audit
                    (id, user_id, event, email, ip_address, user_agent, detail, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    uuid.uuid4().hex,
                    user_id,
                    event,
                    email,
                    ip,
                    user_agent,
                    detail,
                    _now_iso(),
                ),
            )
    except sqlite3.Error:
        logger.exception("Failed to write auth audit event %s", event)


def _rate_limit(action: str, request: Request, max_attempts: int) -> None:
    global _rate_last_cleanup
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    key = (action, ip)
    blocked = False
    with _rate_lock:
        if now - _rate_last_cleanup >= _RATE_CLEANUP_INTERVAL_SECONDS:
            _rate_last_cleanup = now
            for existing_key in list(_rate_hits):
                recent = [
                    stamp
                    for stamp in _rate_hits[existing_key]
                    if now - stamp < _RATE_WINDOW_SECONDS
                ]
                if recent:
                    _rate_hits[existing_key] = recent
                else:
                    _rate_hits.pop(existing_key, None)

        hits = [
            stamp
            for stamp in _rate_hits.get(key, [])
            if now - stamp < _RATE_WINDOW_SECONDS
        ]
        if len(hits) >= max_attempts:
            _rate_hits[key] = hits
            blocked = True
        else:
            hits.append(now)
            _rate_hits[key] = hits
    if blocked:
        _audit("rate_limited", request, detail=action)
        raise HTTPException(
            status_code=429,
            detail="Too many attempts. Please wait a minute and try again.",
        )


def _row_to_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "image": row["image"],
        "email_verified": bool(row["email_verified"]),
        "created_at": row["created_at"],
    }


def _providers_for_user(user_id: str) -> list[str]:
    with _db() as conn:
        rows = conn.execute(
            "SELECT DISTINCT provider_id FROM accounts WHERE user_id = ? ORDER BY provider_id",
            (user_id,),
        ).fetchall()
    return [row["provider_id"] for row in rows]


def _get_user_by_id(user_id: str) -> dict[str, Any] | None:
    with _db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row) if row is not None else None


def _user_payload(user_id: str) -> dict[str, Any] | None:
    user = _get_user_by_id(user_id)
    if user is None:
        return None
    user["providers"] = _providers_for_user(user_id)
    return user


def _create_session(user_id: str, remember: bool = True) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    ttl = settings.session_ttl_seconds if remember else settings.session_short_ttl_seconds
    expires_at = now + ttl
    with _db() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            """
            INSERT INTO sessions
                (id, user_id, token_hash, expires_at, remember, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                uuid.uuid4().hex,
                user_id,
                _token_hash(token),
                expires_at,
                1 if remember else 0,
                _now_iso(),
                _now_iso(),
            ),
        )
    return token


def _cookie_secure() -> bool:
    return settings.base_url.lower().startswith("https://")


def _set_session_cookie(response: Response, token: str, remember: bool) -> None:
    ttl = settings.session_ttl_seconds if remember else settings.session_short_ttl_seconds
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=ttl if remember else None,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )


def _user_from_session_token(
    token: str | None,
) -> tuple[dict[str, Any] | None, bool]:
    if not token:
        return None, False
    token_digest = _token_hash(token)
    now = int(time.time())
    with _db() as conn:
        row = conn.execute(
            """
            SELECT u.*, s.expires_at AS session_expires_at,
                   s.remember AS session_remember,
                   s.updated_at AS session_updated_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (token_digest,),
        ).fetchone()
        if row is None:
            return None, False
        if row["session_expires_at"] <= now:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (token_digest,)
            )
            return None, False

        if settings.session_update_age_seconds > 0:
            try:
                last_updated = datetime.fromisoformat(row["session_updated_at"])
            except (TypeError, ValueError):
                last_updated = None
            if (
                last_updated is not None
                and (datetime.now(timezone.utc) - last_updated).total_seconds()
                >= settings.session_update_age_seconds
            ):
                remember = bool(row["session_remember"])
                ttl = (
                    settings.session_ttl_seconds
                    if remember
                    else settings.session_short_ttl_seconds
                )
                conn.execute(
                    "UPDATE sessions SET expires_at = ?, updated_at = ? WHERE token_hash = ?",
                    (now + ttl, _now_iso(), token_digest),
                )

    user = _row_to_user(row)
    user["providers"] = _providers_for_user(user["id"])
    return user, bool(row["session_remember"])


def get_current_user_optional(request: Request) -> dict[str, Any] | None:
    user, remember = _user_from_session_token(request.cookies.get(SESSION_COOKIE))
    if user is not None:
        request.state.session_remember = remember
    return user


def get_current_user(request: Request) -> dict[str, Any]:
    user = get_current_user_optional(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


def get_verified_user(request: Request) -> dict[str, Any]:
    user = get_current_user(request)
    if not user["email_verified"]:
        raise HTTPException(
            status_code=403,
            detail="Please verify your email address to use the AI agent.",
        )
    return user


def _create_auth_token(user_id: str, kind: str, ttl_seconds: int) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with _db() as conn:
        conn.execute("DELETE FROM auth_tokens WHERE expires_at <= ?", (now,))
        conn.execute(
            """
            INSERT INTO auth_tokens
                (id, user_id, kind, token_hash, expires_at, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                uuid.uuid4().hex,
                user_id,
                kind,
                _token_hash(token),
                now + ttl_seconds,
                _now_iso(),
            ),
        )
    return token


def _delete_auth_token(token: str) -> None:
    with _db() as conn:
        conn.execute(
            "DELETE FROM auth_tokens WHERE token_hash = ?", (_token_hash(token),)
        )


def _supersede_auth_tokens(user_id: str, kind: str, keep_token: str) -> None:
    with _db() as conn:
        conn.execute(
            "DELETE FROM auth_tokens WHERE user_id = ? AND kind = ? AND token_hash != ?",
            (user_id, kind, _token_hash(keep_token)),
        )


def _consume_auth_token(token: str, kind: str) -> str | None:
    if not token:
        return None
    digest = _token_hash(token)
    now = int(time.time())
    with _db() as conn:
        row = conn.execute(
            "SELECT user_id, expires_at FROM auth_tokens WHERE token_hash = ? AND kind = ?",
            (digest, kind),
        ).fetchone()
        if row is None:
            return None
        conn.execute("DELETE FROM auth_tokens WHERE token_hash = ?", (digest,))
        if row["expires_at"] <= now:
            return None
    return row["user_id"]


def _base_url() -> str:
    return settings.base_url.rstrip("/")


async def _send_verification_email(user: dict[str, Any]) -> EmailDelivery:
    kind = "verify_email"
    token = _create_auth_token(user["id"], kind, settings.email_verify_ttl_seconds)
    link = f"{_base_url()}/api/auth/verify-email?token={token}"
    expires = _ttl_label(settings.email_verify_ttl_seconds)
    delivery = await send_email(
        to=user["email"],
        subject=f"Verify your email - {settings.app_name}",
        text=f"Verify your email address: {link}\n\nThis link expires in {expires}.",
        html=(
            "<p>Click the link below to verify your email address:</p>"
            f'<p><a href="{link}">Verify email</a></p>'
            f"<p>This link expires in {expires}.</p>"
        ),
    )
    if delivery == "failed":
        _delete_auth_token(token)
    else:
        _supersede_auth_tokens(user["id"], kind, token)
    return delivery


async def _send_password_reset_email(user: dict[str, Any]) -> EmailDelivery:
    kind = "reset_password"
    token = _create_auth_token(
        user["id"], kind, settings.password_reset_ttl_seconds
    )
    link = f"{_base_url()}/?reset_token={token}"
    expires = _ttl_label(settings.password_reset_ttl_seconds)
    delivery = await send_email(
        to=user["email"],
        subject=f"Reset your password - {settings.app_name}",
        text=f"Reset your password: {link}\n\nThis link expires in {expires}.",
        html=(
            "<p>Click the link below to set a new password:</p>"
            f'<p><a href="{link}">Reset password</a></p>'
            f"<p>This link expires in {expires}.</p>"
        ),
    )
    if delivery == "failed":
        _delete_auth_token(token)
    else:
        _supersede_auth_tokens(user["id"], kind, token)
    return delivery


router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me")
async def me(
    request: Request,
    response: Response,
    user: dict[str, Any] | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if getattr(request.state, "session_remember", False):
        token = request.cookies.get(SESSION_COOKIE)
        if token:
            _set_session_cookie(response, token, True)
    return {"user": user}


@router.post("/sign-up", status_code=201)
async def sign_up(
    payload: SignUpRequest, request: Request, response: Response
) -> dict[str, Any]:
    _rate_limit("sign-up", request, 3)
    name = _normalize_name(payload.name)
    email = _normalize_email(payload.email)
    _validate_password(payload.password)

    user_id = uuid.uuid4().hex
    now = _now_iso()
    password_hash = _hash_password(payload.password)

    try:
        with _db() as conn:
            existing = conn.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing is not None:
                raise HTTPException(
                    status_code=409,
                    detail="An account with this email already exists. Try signing in instead.",
                )
            conn.execute(
                """
                INSERT INTO users
                    (id, name, email, email_verified, image, created_at, updated_at)
                VALUES (?, ?, ?, 0, NULL, ?, ?)
                """,
                (user_id, name, email, now, now),
            )
            conn.execute(
                """
                INSERT INTO accounts
                    (id, user_id, provider_id, account_id, password_hash,
                     created_at, updated_at)
                VALUES (?, ?, 'credential', ?, ?, ?, ?)
                """,
                (uuid.uuid4().hex, user_id, email, password_hash, now, now),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists. Try signing in instead.",
        ) from None

    token = _create_session(user_id, payload.remember)
    _set_session_cookie(response, token, payload.remember)
    user = _user_payload(user_id)
    verification_email: EmailDelivery | None = None
    if user is not None:
        verification_email = await _send_verification_email(user)
        _audit(
            "sign_up",
            request,
            user_id=user_id,
            email=email,
            detail=verification_email,
        )
    return {"user": user, "verification_email": verification_email}


@router.post("/sign-in")
async def sign_in(
    payload: SignInRequest, request: Request, response: Response
) -> dict[str, Any]:
    _rate_limit("sign-in", request, 5)
    email = payload.email.strip().lower()
    with _db() as conn:
        row = conn.execute(
            """
            SELECT u.*, a.password_hash
            FROM users u
            JOIN accounts a
              ON a.user_id = u.id AND a.provider_id = 'credential'
            WHERE u.email = ?
            """,
            (email,),
        ).fetchone()

    if (
        row is None
        or not row["password_hash"]
        or not _verify_password(payload.password, row["password_hash"])
    ):
        _audit("sign_in_failed", request, email=email)
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = _create_session(row["id"], payload.remember)
    _set_session_cookie(response, token, payload.remember)
    _audit("sign_in", request, user_id=row["id"], email=email)
    return {"user": _user_payload(row["id"])}


@router.post("/sign-out")
async def sign_out(request: Request, response: Response) -> dict[str, bool]:
    user = get_current_user_optional(request)
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with _db() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),)
            )
    if user is not None:
        _audit("sign_out", request, user_id=user["id"], email=user["email"])
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.post("/sign-out-all")
async def sign_out_all(
    request: Request,
    response: Response,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, bool]:
    with _db() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
    _audit("sign_out_all", request, user_id=user["id"], email=user["email"])
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.patch("/me")
async def update_profile(
    payload: UpdateProfileRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    _rate_limit("profile_update", request, 10)
    name = _normalize_name(payload.name) if payload.name is not None else user["name"]
    email = (
        _normalize_email(payload.email) if payload.email is not None else user["email"]
    )
    email_changed = email != user["email"]
    now = _now_iso()

    if email_changed:
        with _db() as conn:
            credential = conn.execute(
                """
                SELECT password_hash FROM accounts
                WHERE user_id = ? AND provider_id = 'credential'
                """,
                (user["id"],),
            ).fetchone()
        if credential is None or not credential["password_hash"]:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Set a password in Account settings first, then confirm it "
                    "to change your email address."
                ),
            )
        if not payload.current_password:
            raise HTTPException(
                status_code=400,
                detail="Enter your current password to change your email address.",
            )
        if not _verify_password(
            payload.current_password, credential["password_hash"]
        ):
            raise HTTPException(
                status_code=400,
                detail="Current password is incorrect.",
            )

    try:
        with _db() as conn:
            if email_changed:
                conflict = conn.execute(
                    "SELECT id FROM users WHERE email = ? AND id != ?",
                    (email, user["id"]),
                ).fetchone()
                if conflict is not None:
                    raise HTTPException(
                        status_code=409,
                        detail="An account with this email already exists.",
                    )
            conn.execute(
                """
                UPDATE users
                SET name = ?, email = ?, email_verified = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    name,
                    email,
                    0 if email_changed else int(user["email_verified"]),
                    now,
                    user["id"],
                ),
            )
            if email_changed:
                conn.execute(
                    """
                    UPDATE accounts
                    SET account_id = ?, updated_at = ?
                    WHERE user_id = ? AND provider_id = 'credential'
                    """,
                    (email, now, user["id"]),
                )
                conn.execute(
                    "DELETE FROM auth_tokens WHERE user_id = ? AND kind = 'reset_password'",
                    (user["id"],),
                )
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=409, detail="An account with this email already exists."
        ) from None

    updated = _user_payload(user["id"])
    verification_email: EmailDelivery | None = None
    if email_changed and updated is not None:
        verification_email = await _send_verification_email(updated)
    _audit(
        "profile_updated",
        request,
        user_id=user["id"],
        email=email,
        detail=(
            f"email_changed:{verification_email}"
            if email_changed
            else "name_changed"
        ),
    )
    return {"user": updated, "verification_email": verification_email}


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, bool]:
    _rate_limit("change_password", request, 5)
    _validate_password(payload.new_password)
    new_hash = _hash_password(payload.new_password)
    now = _now_iso()

    with _db() as conn:
        row = conn.execute(
            """
            SELECT id, password_hash FROM accounts
            WHERE user_id = ? AND provider_id = 'credential'
            """,
            (user["id"],),
        ).fetchone()
        if row is None or not row["password_hash"]:
            conn.execute(
                """
                INSERT INTO accounts
                    (id, user_id, provider_id, account_id, password_hash,
                     created_at, updated_at)
                VALUES (?, ?, 'credential', ?, ?, ?, ?)
                """,
                (uuid.uuid4().hex, user["id"], user["email"], new_hash, now, now),
            )
        else:
            if not payload.current_password or not _verify_password(
                payload.current_password, row["password_hash"]
            ):
                raise HTTPException(
                    status_code=400, detail="Current password is incorrect."
                )
            conn.execute(
                "UPDATE accounts SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_hash, now, row["id"]),
            )

    token = request.cookies.get(SESSION_COOKIE)
    current_digest = _token_hash(token) if token else None
    with _db() as conn:
        if current_digest:
            conn.execute(
                "DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                (user["id"], current_digest),
            )
        else:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user["id"],))
        conn.execute(
            "DELETE FROM auth_tokens WHERE user_id = ? AND kind = 'reset_password'",
            (user["id"],),
        )

    _audit("password_changed", request, user_id=user["id"], email=user["email"])
    return {"ok": True}


@router.post("/delete-account")
async def delete_account(
    payload: DeleteAccountRequest,
    request: Request,
    response: Response,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, bool]:
    _rate_limit("delete_account", request, 3)
    if not payload.confirm:
        raise HTTPException(status_code=400, detail="Confirm account deletion first.")
    with _db() as conn:
        row = conn.execute(
            """
            SELECT id, password_hash FROM accounts
            WHERE user_id = ? AND provider_id = 'credential'
            """,
            (user["id"],),
        ).fetchone()

    if row is not None and row["password_hash"]:
        if not payload.password or not _verify_password(
            payload.password, row["password_hash"]
        ):
            raise HTTPException(status_code=400, detail="Incorrect password.")
    elif payload.confirm_email.strip().lower() != user["email"].lower():
        raise HTTPException(
            status_code=400,
            detail="Type your email address to confirm account deletion.",
        )

    with _db() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user["id"],))
    _audit("account_deleted", request, user_id=user["id"], email=user["email"])
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest, request: Request
) -> dict[str, bool]:
    _rate_limit("forgot_password", request, 3)
    email = _normalize_email(payload.email)
    with _db() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email
            FROM users u
            JOIN accounts a
              ON a.user_id = u.id AND a.provider_id = 'credential'
            WHERE u.email = ?
            """,
            (email,),
        ).fetchone()

    if row is not None:
        delivery = await _send_password_reset_email(
            {"id": row["id"], "email": row["email"]}
        )
        _audit(
            "password_reset_requested",
            request,
            user_id=row["id"],
            email=email,
            detail=delivery,
        )
    else:
        _audit("password_reset_requested_unknown", request, email=email)
    return {"ok": True, "email_configured": bool(settings.resend_api_key)}


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest, request: Request
) -> dict[str, bool]:
    _rate_limit("reset_password", request, 5)
    _validate_password(payload.password)
    user_id = _consume_auth_token(payload.token, "reset_password")
    if user_id is None:
        raise HTTPException(
            status_code=400, detail="This reset link is invalid or has expired."
        )

    now = _now_iso()
    with _db() as conn:
        row = conn.execute(
            """
            SELECT id FROM accounts
            WHERE user_id = ? AND provider_id = 'credential'
            """,
            (user_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(
                status_code=400, detail="This reset link is invalid or has expired."
            )
        conn.execute(
            "UPDATE accounts SET password_hash = ?, updated_at = ? WHERE id = ?",
            (_hash_password(payload.password), now, row["id"]),
        )
        conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM auth_tokens WHERE user_id = ?", (user_id,))

    _audit("password_reset_completed", request, user_id=user_id)
    return {"ok": True}


@router.post("/resend-verification")
async def resend_verification(
    request: Request,
    user: dict[str, Any] = Depends(get_current_user),
) -> dict[str, Any]:
    _rate_limit("resend_verification", request, 3)
    if user["email_verified"]:
        return {"ok": True, "email": "already_verified"}
    delivery = await _send_verification_email(user)
    _audit(
        "verification_resent",
        request,
        user_id=user["id"],
        email=user["email"],
        detail=delivery,
    )
    if delivery == "failed":
        raise HTTPException(
            status_code=502,
            detail="Could not send the verification email. Please try again.",
        )
    return {"ok": True, "email": delivery}


@router.get("/verify-email")
async def verify_email(
    request: Request, token: str = Query(default="")
) -> RedirectResponse:
    user_id = _consume_auth_token(token, "verify_email")
    if user_id is None:
        return _auth_error_redirect("verify_failed")
    with _db() as conn:
        conn.execute(
            "UPDATE users SET email_verified = 1, updated_at = ? WHERE id = ?",
            (_now_iso(), user_id),
        )
    _audit("email_verified", request, user_id=user_id)
    return RedirectResponse(url="/?notice=email_verified", status_code=302)


def _google_redirect_uri() -> str:
    return f"{_base_url()}/api/auth/google/callback"


def _auth_error_redirect(code: str) -> RedirectResponse:
    return RedirectResponse(url=f"/?auth_error={code}", status_code=302)


def _clear_oauth_cookies(response: Response) -> None:
    response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
    response.delete_cookie(OAUTH_MODE_COOKIE, path="/api/auth")


def _oauth_error_redirect(code: str) -> RedirectResponse:
    response = _auth_error_redirect(code)
    _clear_oauth_cookies(response)
    return response


def _oauth_notice_redirect(notice: str) -> RedirectResponse:
    response = RedirectResponse(url=f"/?notice={notice}", status_code=302)
    _clear_oauth_cookies(response)
    return response


@router.get("/google")
async def google_login(
    request: Request,
    link: bool = Query(default=False),
) -> RedirectResponse:
    current_user = get_current_user_optional(request) if link else None
    if link and current_user is None:
        return _oauth_error_redirect("google_link_requires_signin")
    if not settings.google_client_id or not settings.google_client_secret:
        return _oauth_error_redirect("google_not_configured")

    state = secrets.token_urlsafe(24)
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": _google_redirect_uri(),
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "prompt": "select_account",
        "include_granted_scopes": "true",
    }
    response = RedirectResponse(
        url=f"{GOOGLE_AUTH_URL}?{urlencode(params)}", status_code=302
    )
    cookie_options = {
        "max_age": 600,
        "httponly": True,
        "secure": _cookie_secure(),
        "samesite": "lax",
        "path": "/api/auth",
    }
    response.set_cookie(key=OAUTH_STATE_COOKIE, value=state, **cookie_options)
    response.set_cookie(
        key=OAUTH_MODE_COOKIE, value="link" if link else "login", **cookie_options
    )
    _audit(
        "google_login_started",
        request,
        user_id=current_user["id"] if current_user else None,
        detail="link" if link else "login",
    )
    return response


def _upsert_google_user(
    sub: str, email: str, name: str, image: str | None
) -> str:
    now = _now_iso()
    with _db() as conn:
        linked = conn.execute(
            """
            SELECT user_id FROM accounts
            WHERE provider_id = 'google' AND account_id = ?
            """,
            (sub,),
        ).fetchone()
        if linked is not None:
            user_id = linked["user_id"]
            conn.execute(
                """
                UPDATE users
                SET name = ?, image = COALESCE(?, image), updated_at = ?
                WHERE id = ?
                """,
                (name, image, now, user_id),
            )
            return user_id

        existing_user = conn.execute(
            "SELECT id, email_verified FROM users WHERE email = ?", (email,)
        ).fetchone()
        if existing_user is not None:
            if not existing_user["email_verified"]:
                raise _AccountLinkError("google_account_exists")
            user_id = existing_user["id"]
            conn.execute(
                """
                INSERT INTO accounts
                    (id, user_id, provider_id, account_id, password_hash,
                     created_at, updated_at)
                VALUES (?, ?, 'google', ?, NULL, ?, ?)
                """,
                (uuid.uuid4().hex, user_id, sub, now, now),
            )
            conn.execute(
                """
                UPDATE users
                SET image = COALESCE(?, image), updated_at = ?
                WHERE id = ?
                """,
                (image, now, user_id),
            )
            return user_id

        user_id = uuid.uuid4().hex
        conn.execute(
            """
            INSERT INTO users
                (id, name, email, email_verified, image, created_at, updated_at)
            VALUES (?, ?, ?, 1, ?, ?, ?)
            """,
            (user_id, name, email, image, now, now),
        )
        conn.execute(
            """
            INSERT INTO accounts
                (id, user_id, provider_id, account_id, password_hash,
                 created_at, updated_at)
            VALUES (?, ?, 'google', ?, NULL, ?, ?)
            """,
            (uuid.uuid4().hex, user_id, sub, now, now),
        )
        return user_id


def _link_google_account(user_id: str, sub: str, image: str | None) -> None:
    now = _now_iso()
    with _db() as conn:
        linked = conn.execute(
            "SELECT user_id FROM accounts WHERE provider_id = 'google' AND account_id = ?",
            (sub,),
        ).fetchone()
        if linked is not None:
            if linked["user_id"] != user_id:
                raise _AccountLinkError("google_already_linked_other")
        else:
            conn.execute(
                """
                INSERT INTO accounts
                    (id, user_id, provider_id, account_id, password_hash,
                     created_at, updated_at)
                VALUES (?, ?, 'google', ?, NULL, ?, ?)
                """,
                (uuid.uuid4().hex, user_id, sub, now, now),
            )
        conn.execute(
            """
            UPDATE users
            SET email_verified = 1, image = COALESCE(?, image), updated_at = ?
            WHERE id = ?
            """,
            (image, now, user_id),
        )


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
) -> RedirectResponse:
    expected_state = request.cookies.get(OAUTH_STATE_COOKIE)
    mode = request.cookies.get(OAUTH_MODE_COOKIE) or "login"

    if error:
        _audit("google_oauth_denied", request, detail=error[:120])
        return _oauth_error_redirect("google_denied")

    if (
        not code
        or not state
        or not expected_state
        or not hmac.compare_digest(state, expected_state)
    ):
        _audit("google_oauth_state_mismatch", request)
        return _oauth_error_redirect("google_state")

    if not settings.google_client_id or not settings.google_client_secret:
        return _oauth_error_redirect("google_not_configured")

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            token_response = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "code": code,
                    "grant_type": "authorization_code",
                    "redirect_uri": _google_redirect_uri(),
                },
            )
            token_response.raise_for_status()
            access_token = token_response.json().get("access_token")
            if not access_token:
                raise ValueError("Google token response had no access_token.")
            info_response = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            info_response.raise_for_status()
            profile = info_response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Google OAuth failed: %s", exc)
        _audit("google_oauth_failed", request, detail=str(exc)[:200])
        return _oauth_error_redirect("google_failed")

    sub = str(profile.get("sub") or "")
    email = str(profile.get("email") or "").strip().lower()
    raw_verified = profile.get("email_verified")
    email_verified = (
        raw_verified.lower() == "true"
        if isinstance(raw_verified, str)
        else bool(raw_verified)
    )
    if not sub or not email or not email_verified:
        _audit("google_oauth_unverified_email", request, email=email or None)
        return _oauth_error_redirect("google_email_unverified")

    display_name = " ".join(
        str(profile.get("name") or email.split("@")[0]).split()
    )[:80]
    image = profile.get("picture") or None

    if mode == "link":
        current_user = get_current_user_optional(request)
        if current_user is None:
            return _oauth_error_redirect("google_link_requires_signin")
        if email != current_user["email"].lower():
            _audit(
                "google_link_email_mismatch",
                request,
                user_id=current_user["id"],
                email=email,
            )
            return _oauth_error_redirect("google_email_mismatch")
        try:
            _link_google_account(current_user["id"], sub, image)
        except _AccountLinkError as exc:
            return _oauth_error_redirect(str(exc))
        _audit(
            "google_linked",
            request,
            user_id=current_user["id"],
            email=email,
        )
        return _oauth_notice_redirect("google_linked")

    try:
        user_id = _upsert_google_user(sub, email, display_name, image)
    except _AccountLinkError:
        _audit("google_account_link_blocked", request, email=email)
        return _oauth_error_redirect("google_account_exists")

    token = _create_session(user_id, remember=True)
    _audit("google_sign_in", request, user_id=user_id, email=email)
    response = RedirectResponse(url="/", status_code=302)
    _set_session_cookie(response, token, True)
    _clear_oauth_cookies(response)
    return response


_init_db()
