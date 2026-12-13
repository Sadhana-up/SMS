import asyncio

from app.models import Job, JobStatus


class JobStore:
    """In-memory job store with per-job pub/sub for SSE.

    Swap for Postgres + Redis later without touching the route layer.
    """

    def __init__(self) -> None:
        self._jobs: dict[str, Job] = {}
        self._subscribers: dict[str, set[asyncio.Queue[Job]]] = {}

    def create(self, job: Job) -> Job:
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
        return status in (JobStatus.done, JobStatus.error)


store = JobStore()
