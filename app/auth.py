"""Email/password and Google OAuth authentication.

Sessions are stored server-side in SQLite and referenced by an HttpOnly
cookie. Email/password rules mirror the Lucent app: 8-128 character
passwords, Google OAuth as an optional provider, and 7-day sessions.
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

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
SESSION_COOKIE = "crx_session"
OAUTH_STATE_COOKIE = "crx_oauth_state"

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
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user_id ON sessions(user_id);
"""


class SignUpRequest(BaseModel):
    name: str
    email: str
    password: str


class SignInRequest(BaseModel):
    email: str
    password: str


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


def _init_db() -> None:
    with _db() as conn:
        conn.executescript(_SCHEMA)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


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


def _rate_limit(action: str, request: Request, max_attempts: int) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    key = (action, ip)
    with _rate_lock:
        hits = [stamp for stamp in _rate_hits.get(key, []) if now - stamp < 60]
        if len(hits) >= max_attempts:
            _rate_hits[key] = hits
            raise HTTPException(
                status_code=429,
                detail="Too many attempts. Please wait a minute and try again.",
            )
        hits.append(now)
        _rate_hits[key] = hits


def _row_to_user(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": row["id"],
        "name": row["name"],
        "email": row["email"],
        "image": row["image"],
        "email_verified": bool(row["email_verified"]),
        "created_at": row["created_at"],
    }


def _get_user_by_id(user_id: str) -> dict[str, Any] | None:
    with _db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _row_to_user(row) if row is not None else None


def _create_session(user_id: str, request: Request) -> str:
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    expires_at = now + settings.session_ttl_seconds
    with _db() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        conn.execute(
            """
            INSERT INTO sessions
                (id, user_id, token_hash, expires_at, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                uuid.uuid4().hex,
                user_id,
                _token_hash(token),
                expires_at,
                _now_iso(),
                _now_iso(),
            ),
        )
    return token


def _cookie_secure() -> bool:
    return settings.base_url.lower().startswith("https://")


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/",
    )


def _user_from_session_token(token: str | None) -> dict[str, Any] | None:
    if not token:
        return None
    token_digest = _token_hash(token)
    with _db() as conn:
        row = conn.execute(
            """
            SELECT u.*, s.expires_at AS session_expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (token_digest,),
        ).fetchone()
        if row is None:
            return None
        if row["session_expires_at"] <= int(time.time()):
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (token_digest,)
            )
            return None
    return _row_to_user(row)


def get_current_user_optional(request: Request) -> dict[str, Any] | None:
    return _user_from_session_token(request.cookies.get(SESSION_COOKIE))


def get_current_user(request: Request) -> dict[str, Any]:
    user = get_current_user_optional(request)
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    return user


router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.get("/me")
async def me(
    user: dict[str, Any] | None = Depends(get_current_user_optional),
) -> dict[str, Any]:
    if user is None:
        raise HTTPException(status_code=401, detail="Not authenticated.")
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

    token = _create_session(user_id, request)
    _set_session_cookie(response, token)
    return {"user": _get_user_by_id(user_id)}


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
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    token = _create_session(row["id"], request)
    _set_session_cookie(response, token)
    return {"user": _row_to_user(row)}


@router.post("/sign-out")
async def sign_out(request: Request, response: Response) -> dict[str, bool]:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with _db() as conn:
            conn.execute(
                "DELETE FROM sessions WHERE token_hash = ?", (_token_hash(token),)
            )
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


def _google_redirect_uri() -> str:
    return f"{settings.base_url.rstrip('/')}/api/auth/google/callback"


def _auth_error_redirect(code: str) -> RedirectResponse:
    return RedirectResponse(url=f"/?auth_error={code}", status_code=302)


@router.get("/google")
async def google_login() -> RedirectResponse:
    if not settings.google_client_id or not settings.google_client_secret:
        return _auth_error_redirect("google_not_configured")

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
    response.set_cookie(
        key=OAUTH_STATE_COOKIE,
        value=state,
        max_age=600,
        httponly=True,
        secure=_cookie_secure(),
        samesite="lax",
        path="/api/auth",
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


@router.get("/google/callback")
async def google_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
) -> RedirectResponse:
    expected_state = request.cookies.get(OAUTH_STATE_COOKIE)

    if error:
        response = _auth_error_redirect("google_denied")
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
        return response

    if (
        not code
        or not state
        or not expected_state
        or not hmac.compare_digest(state, expected_state)
    ):
        response = _auth_error_redirect("google_state")
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
        return response

    if not settings.google_client_id or not settings.google_client_secret:
        return _auth_error_redirect("google_not_configured")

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
        response = _auth_error_redirect("google_failed")
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
        return response

    sub = str(profile.get("sub") or "")
    email = str(profile.get("email") or "").strip().lower()
    raw_verified = profile.get("email_verified")
    email_verified = (
        raw_verified.lower() == "true"
        if isinstance(raw_verified, str)
        else bool(raw_verified)
    )
    if not sub or not email or not email_verified:
        response = _auth_error_redirect("google_email_unverified")
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
        return response

    display_name = " ".join(
        str(profile.get("name") or email.split("@")[0]).split()
    )[:80]
    image = profile.get("picture") or None

    try:
        user_id = _upsert_google_user(sub, email, display_name, image)
    except _AccountLinkError:
        response = _auth_error_redirect("google_account_exists")
        response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
        return response

    token = _create_session(user_id, request)
    response = RedirectResponse(url="/", status_code=302)
    _set_session_cookie(response, token)
    response.delete_cookie(OAUTH_STATE_COOKIE, path="/api/auth")
    return response


_init_db()
