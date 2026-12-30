import asyncio
import time

from app.config import settings
from app.models import Job, JobStatus


class JobStore:
    """In-memory job store with per-job pub/sub for SSE.

    Swap for Postgres + Redis later without touching the route layer.
    """

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._subscribers: dict[str, set[asyncio.Queue[Job]]] = {}

    def create(self, job: Job) -> Job:
        self._evict()
        self._jobs[job.id] = job
        self._notify(job)
        return job

    def get(self, job_id: str) -> Job | None:
        return self._jobs.get(job_id)

    def update(self, job_id: str, **fields: object) -> Job | None:
        job = self._jobs.get(job_id)
        if job is None:
            return None
        job = job.model_copy(update=fields)
        self._jobs[job_id] = job
        self._notify(job)
        return job

    def count_active(self, user_id: str) -> int:
        return sum(
            1
            for job in self._jobs.values()
            if job.user_id == user_id and not self.is_terminal(job.status)
        )

    def _evict(self) -> None:
        now = time.time()
        if settings.job_ttl_seconds > 0:
            for job_id, job in list(self._jobs.items()):
                if (
                    self.is_terminal(job.status)
                    and now - job.created_at > settings.job_ttl_seconds
                ):
                    self._jobs.pop(job_id, None)
                    self._subscribers.pop(job_id, None)

        overflow = len(self._jobs) - max(0, settings.max_jobs)
        if overflow <= 0:
            return
        terminal = sorted(
            (job for job in self._jobs.values() if self.is_terminal(job.status)),
            key=lambda job: job.created_at,
        )
        for job in terminal[:overflow]:
            self._jobs.pop(job.id, None)
            self._subscribers.pop(job.id, None)

    def subscribe(self, job_id: str) -> asyncio.Queue[Job]:
        queue: asyncio.Queue[Job] = asyncio.Queue()
        self._subscribers.setdefault(job_id, set()).add(queue)
        return queue

    def unsubscribe(self, job_id: str, queue: asyncio.Queue[Job]) -> None:
        subscribers = self._subscribers.get(job_id)
        if subscribers is None:
            return
        subscribers.discard(queue)
        if not subscribers:
            self._subscribers.pop(job_id, None)

    def _notify(self, job: Job) -> None:
        for queue in self._subscribers.get(job.id, set()):
            try:
                queue.put_nowait(job)
            except asyncio.QueueFull:
                pass

    @staticmethod
    def is_terminal(status: JobStatus) -> bool:
        return status in (
            JobStatus.storyboard_ready,
            JobStatus.done,
            JobStatus.error,
        )


store = JobStore()
