from pathlib import Path

from app.ai import run_plan, run_research
from app.models import JobStatus, Lesson
from app.store import store

LESSONS_DIR = Path(__file__).resolve().parent.parent / "output" / "lessons"


def save_lesson_json(job_id: str, lesson: Lesson) -> Path:
    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    path = LESSONS_DIR / f"{job_id}.json"
    path.write_text(lesson.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


async def run_pipeline(job_id: str, question: str) -> None:
    """Background job: question -> research -> validated lesson/storyboard.

    Later stages slot in here: TTS per scene, ffprobe duration, enqueue render.
    """
    try:
        store.update(
            job_id,
            status=JobStatus.scripting,
            progress=10,
            message="Analyzing the question...",
        )

        store.update(job_id, progress=30, message="Researching the topic with ADK...")
        research = await run_research(question)

        store.update(
            job_id,
            progress=60,
            message="Explanation ready. Planning the scenes with ADK...",
            research=research,
        )

        lesson = await run_plan(question, research)
        lesson_file = save_lesson_json(job_id, lesson)

        store.update(
            job_id,
            progress=100,
            message="Storyboard ready.",
            lesson=lesson,
            lesson_file=str(lesson_file),
            status=JobStatus.storyboard_ready,
        )
    except Exception as exc:  # noqa: BLE001
        store.update(
            job_id,
            status=JobStatus.error,
            message="Something went wrong.",
            error=str(exc),
        )
