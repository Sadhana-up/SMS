# CRX Explainer

Ask a question, get an animated explainer video with voice over.

Current status: **ADK research + scene planning**. A question is researched by
a Google ADK agent and turned into a Pydantic-validated scene plan by a second
ADK planner agent. TTS, rendering, and video playback are not wired up yet.

See `PROCEDURE.txt` for the full pipeline plan and `TECH_STACK.txt` for tools.

## Requirements

- Python 3.11+
- [`uv`](https://docs.astral.sh/uv/)
- (later, for rendering) Node 18+, ffmpeg/ffprobe, Remotion

## Setup

```bash
uv sync
```

## Run

```bash
uv run uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000

## Auth

Users sign in with email + password or Google OAuth. Sessions are stored in
SQLite (`data/auth.db`) and the browser gets an HttpOnly `crx_session` cookie.
"Remember me" sessions use a 7-day cookie extended while active; otherwise the
server session expires after 12 hours of inactivity and is refreshed while
active. The question and job endpoints require a session and a verified email.

Email verification and password-reset links are sent with Resend when
`RESEND_API_KEY` is configured; otherwise links are logged to the server log
for local development. Password resets revoke all sessions, changing a
password revokes other sessions, and account changes are recorded in the
`auth_audit` table.

To enable Google sign-in, set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` in
`.env` and add `http://127.0.0.1:8000/api/auth/google/callback` as an
authorized redirect URI. If `CRX_BASE_URL` changes, update the redirect URI to
use that host. Signed-in users can connect Google from Account settings; the
Google email must match their account email.

## API

| Method | Path                      | Description                                   |
| ------ | ------------------------- | --------------------------------------------- |
| GET    | `/api/health`             | Health check                                  |
| POST   | `/api/auth/sign-up`       | `{"name","email","password","remember"}`, creates session |
| POST   | `/api/auth/sign-in`       | `{"email","password","remember"}`, creates session |
| POST   | `/api/auth/sign-out`      | Ends session and clears cookie                |
| POST   | `/api/auth/sign-out-all`  | Ends all sessions for the user                |
| GET    | `/api/auth/me`            | Current user + linked providers               |
| PATCH  | `/api/auth/me`            | Update name/email (re-verifies new email)     |
| POST   | `/api/auth/change-password` | Change or set password                      |
| POST   | `/api/auth/delete-account` | Delete account (password confirmation)       |
| POST   | `/api/auth/forgot-password` | Send password-reset link                    |
| POST   | `/api/auth/reset-password` | Reset password from token                    |
| POST   | `/api/auth/resend-verification` | Resend verification link                |
| GET    | `/api/auth/verify-email`  | Verify email from link                        |
| GET    | `/api/auth/google`        | Starts Google OAuth flow (`?link=1` links)    |
| GET    | `/api/auth/google/callback` | Google OAuth callback                       |
| POST   | `/api/ask`                | Accepts `{"question": "..."}`, returns job id |
| GET    | `/api/jobs/{id}`          | Current job status + storyboard               |
| GET    | `/api/jobs/{id}/events`   | SSE stream of progress updates                |
| GET    | `/api/jobs/{id}/manifest` | Final lesson manifest (409 until ready)       |

Example:

```bash
curl -c cookies.txt -X POST http://127.0.0.1:8000/api/auth/sign-up \
  -H 'Content-Type: application/json' \
  -d '{"name":"Ada","email":"ada@example.com","password":"password123"}'

curl -b cookies.txt -X POST http://127.0.0.1:8000/api/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"I don'"'"'t understand photosynthesis"}'
```

## Project layout

```
app/
  main.py      FastAPI app, static mount, entrypoint
  config.py    Settings (fps, resolution, auth, email)
  auth.py      Email/password + Google OAuth sessions
  email.py     Resend email sender with dev console fallback
  models.py    Scene / Lesson / Job schema
  store.py     In-memory job store + SSE pub/sub
  pipeline.py  question -> research -> scene plan
  routes.py    API routes
  ai/
    researcher.py  ADK agent: explanation + narration
    planner.py     ADK agent: structured lesson JSON
static/        Frontend (auth, ask form, progress, storyboard)
```

## Next steps

1. Add per-scene TTS and measure duration with ffprobe.
2. Build the Remotion `Lesson` composition and render chunks.
3. Stream finished clips to the frontend.
