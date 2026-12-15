import asyncio
import uuid

from fastapi import APIRouter, HTTPException, Request
from sse_starlette.sse import EventSourceResponse

from app.models import AskRequest, Job
from app.pipeline import run_pipeline
from app.store import store

router = APIRouter(prefix="/api")

_background_tasks: set[asyncio.Task[None]] = set()


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/ask", status_code=202)
async def ask(payload: AskRequest) -> Job:
    job = Job(id=uuid.uuid4().hex, question=payload.question.strip())
    store.create(job)

    task = asyncio.create_task(run_pipeline(job.id, job.question))
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)

    return job


@router.get("/jobs/{job_id}")
async def get_job(job_id: str) -> Job:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.get("/jobs/{job_id}/events")
async def job_events(job_id: str, request: Request) -> EventSourceResponse:
    if store.get(job_id) is None:
        raise HTTPException(status_code=404, detail="Job not found")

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
async def get_manifest(job_id: str) -> dict[str, object]:
    job = store.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.lesson is None:
        raise HTTPException(status_code=409, detail="Storyboard not ready yet")
    return {
        "job_id": job.id,
        "lesson": job.lesson.model_dump(),
        "file": job.lesson_file,
    }
