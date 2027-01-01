import logging
from pathlib import Path

from app.ai import run_plan, run_research
from app.ai.moderator import PolicyViolationError, check_question
from app.ai.researcher import OutOfScopeError
from app.models import JobStatus, Lesson
from app.store import store

logger = logging.getLogger(__name__)

LESSONS_DIR = Path(__file__).resolve().parent.parent / "output" / "lessons"

_POLICY_MESSAGES = {
    "harmful": (
        "I can't help with harmful or unsafe requests. Please ask an "
        "educational question instead."
    ),
    "non_educational": (
        "This app only creates educational explanations. Try asking about a "
        "concept, event, or subject you want to understand."
    ),
    "prompt_injection": (
        "Please ask a normal educational question about a topic you want to "
        "learn."
    ),
}
_DEFAULT_POLICY_MESSAGE = (
    "This question is outside the app's educational scope. Please ask a "
    "learning question."
)


def save_lesson_json(job_id: str, lesson: Lesson) -> Path:
    LESSONS_DIR.mkdir(parents=True, exist_ok=True)
    path = LESSONS_DIR / f"{job_id}.json"
    path.write_text(lesson.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return path


def _policy_message(category: str) -> str:
    return _POLICY_MESSAGES.get(category, _DEFAULT_POLICY_MESSAGE)


async def run_pipeline(job_id: str, question: str) -> None:
    """Background job: question -> policy gate -> research -> lesson/storyboard.

    Later stages slot in here: TTS per scene, ffprobe duration, enqueue render.
    """
    try:
        store.update(
            job_id,
            progress=5,
            message="Reviewing the question...",
        )
        decision = await check_question(question)
        if not decision.allowed:
            raise PolicyViolationError(decision.category)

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
    except PolicyViolationError as exc:
        logger.info("Job %s blocked by policy (%s)", job_id, exc.category)
        store.update(
            job_id,
            status=JobStatus.error,
            progress=100,
            message="Question not accepted.",
            error=_policy_message(exc.category),
        )
    except OutOfScopeError:
        logger.info("Job %s rejected by researcher as out of scope", job_id)
        store.update(
            job_id,
            status=JobStatus.error,
            progress=100,
            message="Question not accepted.",
            error=_policy_message("non_educational"),
        )
    except Exception:  # noqa: BLE001
        logger.exception("Job %s failed", job_id)
        store.update(
            job_id,
            status=JobStatus.error,
            progress=100,
            message="Something went wrong.",
            error=(
                "Something went wrong while generating this explanation. "
                "Please try again."
            ),
        )
