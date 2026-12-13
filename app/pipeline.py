from app.ai import run_research
from app.config import settings
from app.models import JobStatus, Lesson, Scene, Visual, VisualType
from app.store import store


def build_storyboard(question: str) -> Lesson:
    """Placeholder script generator.

    TODO: replace with an LLM call that returns this same JSON shape
    (structured output, validated by Pydantic). Keeping the contract stable
    lets the renderer and frontend stay identical when the real LLM lands.
    """
    topic = question.strip().rstrip("?.")

    scenes = [
        Scene(
            id="s1",
            heading="The Big Question",
            narration=f"Let's break down the question: {topic}.",
            visual=Visual(type=VisualType.title, elements=[topic]),
        ),
        Scene(
            id="s2",
            heading="What It Means",
            narration=f"Here is a simple definition of {topic} in plain language.",
            visual=Visual(
                type=VisualType.bullets,
                bullets=["Plain-language definition", "Why it matters", "Where you see it"],
            ),
        ),
        Scene(
            id="s3",
            heading="A Visual Model",
            narration="A quick diagram helps connect the key parts together.",
            visual=Visual(
                type=VisualType.diagram,
                elements=["input", "process", "output"],
            ),
        ),
        Scene(
            id="s4",
            heading="In Summary",
            narration=f"That is how you can think about {topic}.",
            visual=Visual(type=VisualType.bullets, bullets=["Key idea", "One example", "Try it yourself"]),
        ),
    ]

    return Lesson(
        title=topic,
        fps=settings.fps,
        width=settings.width,
        height=settings.height,
        scenes=scenes,
    )


async def run_pipeline(job_id: str, question: str) -> None:
    """Background job: question -> validated lesson/storyboard.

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
            message="Explanation ready. Drafting the storyboard...",
            research=research,
        )

        lesson = build_storyboard(question)

        store.update(
            job_id,
            progress=100,
            message="Storyboard ready.",
            lesson=lesson,
            status=JobStatus.storyboard_ready,
        )
    except Exception as exc:  # noqa: BLE001
        store.update(
            job_id,
            status=JobStatus.error,
            message="Something went wrong.",
            error=str(exc),
        )
