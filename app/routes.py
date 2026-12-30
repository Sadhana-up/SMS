import asyncio
import uuid
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.auth import get_verified_user
from app.config import settings
from app.limits import SlidingWindowLimiter
from app.models import AskRequest, Job
from app.pipeline import run_pipeline
from app.store import store

router = APIRouter(prefix="/api")

_ask_limiter = SlidingWindowLimiter()
_background_tasks: set[asyncio.Task[None]] = set()


def _enforce_ask_limits(request: Request, user: dict[str, Any]) -> None:
    if (
        settings.max_active_jobs_per_user > 0
        and store.count_active(user["id"]) >= settings.max_active_jobs_per_user
    ):
        raise HTTPException(
            status_code=429,
            detail=(
                "You already have explanations in progress. Wait for them to "
                "finish before asking another question."
            ),
        )

    ip = request.client.host if request.client else "unknown"
    checks = (
        (
            f"ask:user:{user['id']}",
            settings.ask_user_limit,
            settings.ask_user_window_seconds,
        ),
        (
            f"ask:ip:{ip}",
            settings.ask_ip_limit,
            settings.ask_ip_window_seconds,
        ),
    )
    for key, limit, window in checks:
        allowed, retry_after = _ask_limiter.check(key, limit, window)
        if not allowed:
            raise HTTPException(
                status_code=429,
                detail="You're asking too many questions. Please wait and try again.",
                headers={"Retry-After": str(retry_after)},
            )


def _owned_job(job_id: str, user: dict[str, Any]) -> Job:
    job = store.get(job_id)
    if job is None or job.user_id != user["id"]:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/ask", status_code=202)
async def ask(
    payload: AskRequest,
    request: Request,
    user: dict[str, Any] = Depends(get_verified_user),
) -> Job:
    _enforce_ask_limits(request, user)
    job = Job(
        id=uuid.uuid4().hex,
        question=payload.question.strip(),
        user_id=user["id"],
    )
    store.create(job)

    task = asyncio.create_task(run_pipeline(job.id, job.question))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    return job


@router.get("/jobs/{job_id}")
async def get_job(
    job_id: str, user: dict[str, Any] = Depends(get_verified_user)
) -> Job:
    return _owned_job(job_id, user)


@router.get("/jobs/{job_id}/events")
async def job_events(
    job_id: str,
    request: Request,
    user: dict[str, Any] = Depends(get_verified_user),
) -> EventSourceResponse:
    _owned_job(job_id, user)

    queue = store.subscribe(job_id)

    async def event_generator():
        try:
            current = store.get(job_id)
            while True:
                if current is not None:
                    yield {"event": "progress", "data": current.model_dump_json()}
                    if store.is_terminal(current.status):
                        break
                try:
                    current = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield {"comment": "keep-alive"}
                    current = store.get(job_id)
                if await request.is_disconnected():
                    break
        finally:
            store.unsubscribe(job_id, queue)

    return EventSourceResponse(event_generator())


@router.get("/jobs/{job_id}/manifest")
async def get_manifest(
    job_id: str, user: dict[str, Any] = Depends(get_verified_user)
) -> dict[str, object]:
    job = _owned_job(job_id, user)
    if job.lesson is None:
        raise HTTPException(status_code=409, detail="Storyboard not ready yet")
    return {
        "job_id": job.id,
        "lesson": job.lesson.model_dump(),
        "file": Path(job.lesson_file).name if job.lesson_file else None,
    }
