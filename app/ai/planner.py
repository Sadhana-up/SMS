"""Step 3: Google ADK scene planner.

Takes the user's question and the researcher's explanation/narration and turns
them into a structured, Pydantic-validated ``Lesson`` scene plan that the
translator and Remotion renderer can consume.
"""

from __future__ import annotations

import json
import os
import uuid

from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types
from pydantic import BaseModel, Field, ValidationError

from app.ai.researcher import _require_api_key
from app.config import settings
from app.models import Lesson, Scene, Visual, VisualType

load_dotenv()

os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "False")

APP_NAME = "crx-planner"
USER_ID = "local-user"
OUTPUT_KEY = "lesson"
MAX_ATTEMPTS = 2

_WORDS_PER_SECOND = 2.5
_MIN_SCENE_SEC = 3.0


class LessonPlanVisual(BaseModel):
    type: VisualType = Field(
        description="One of: title, bullets, diagram, equation.",
    )
    elements: list[str] = Field(
        default_factory=list,
        description=(
            "Short labels or expressions. Use for title, diagram, and equation "
            "scenes; leave empty for bullets scenes."
        ),
    )
    bullets: list[str] = Field(
        default_factory=list,
        description="Concise bullet points. Use only for bullets scenes.",
    )


class LessonPlanScene(BaseModel):
    id: str = Field(description='Sequential scene id starting at "s1".')
    heading: str = Field(description="Short scene heading, 2-6 words.")
    narration: str = Field(
        description=(
            "Proper spoken explanation of this scene's idea (35-80 words normally, "
            "60-120 words for a detailed video request): define, explain how and "
            "why, and give a takeaway or example. Plain text, no markdown."
        ),
    )
    visual: LessonPlanVisual
    duration_sec: float = Field(
        description=(
            "Estimated spoken duration in seconds, based on about 2.5 words per "
            "second (12-30 seconds normally, 25-50 seconds for a detailed request)."
        ),
    )


class LessonPlan(BaseModel):
    title: str = Field(description="Short descriptive lesson title.")
    scenes: list[LessonPlanScene] = Field(
        description=(
            "Ordered list of 5 to 8 scenes normally, or 8 to 12 scenes for a "
            "detailed YouTube-style video request."
        ),
    )


_INSTRUCTION = """You are the scene-planning step of an educational video generator.

You receive a user's question and research material containing an explanation
and spoken narration. Return a complete, detailed lesson plan for an explainer
video that thoroughly teaches the topic using only the research material.

Match the depth, length, and style the user asks for:
- Normally produce a 1.5 to 3 minute video with 5 to 8 scenes.
- If the user asks for a detailed, long, in-depth, or YouTube-style video,
  produce a 4 to 6 minute video with 8 to 12 scenes. Use a compelling opening
  hook, a brief roadmap, deeper step-by-step explanations, a fuller
  mathematical/physical derivation, a memorable analogy, multiple concrete
  examples, a misconception or limitation, and a satisfying recap. Expand with
  genuinely useful content, never filler.

Required teaching arc (cover every beat; use more scenes when detailed):
1. Opening hook with a "title" visual.
2. Core definition and intuition.
3. How it works, step by step, using a "diagram" visual where helpful.
4. The mathematics, physics, or formal principles behind it. Use an "equation"
   visual when a formula is central; otherwise use a diagram or bullets. Adapt
   to the subject: explain variables, units, or key laws in plain language.
5. Two or more concrete examples or real-world applications.
6. A common misconception, limitation, or why it matters.
7. Short recap.

Requirements:
- Produce 5 to 8 scenes normally, or 8 to 12 scenes for a detailed request,
  covering the arc without repeating the same point.
- Set title to a short, descriptive lesson title.
- Use sequential scene ids "s1", "s2", ... in order.
- Keep heading short (2-6 words).
- Narration must sound natural when spoken aloud: 35-80 words per scene normally
  (60-120 words per scene for a detailed request), plain text, short sentences,
  no markdown, no bullet symbols, no stage directions. Base each scene on the
  research narration and keep facts accurate.
- Every scene's narration must be a proper explanation of its topic, not a
  teaser or transition. Define key terms, explain how and why the idea works,
  describe cause and effect, include a concrete detail, analogy, or example
  where useful, and finish with a clear takeaway. Never write vague lines like
  "In this video we will learn about X" without explaining X.
- When the topic involves mathematics, physics, or another formal subject, put
  the actual equation, law, or principle in the scene's narration and visual
  elements (for example "F = G * m1 * m2 / r^2") and explain what each symbol
  or term means in plain language.
- Estimate duration_sec for every scene from narration length (about 2.5 words
  per second, typically 12-30 seconds normally or 25-50 seconds for a detailed
  request, include a short pause).
- Choose one visual type per scene:
  - "title": for the opening scene; put 1-2 short topic/title items in elements.
  - "bullets": for 2-6 concise points; put them in bullets and leave elements empty.
  - "diagram": for a sequence or relationship; put 2-8 short labels in elements
    and leave bullets empty.
  - "equation": for a central formula; put 1-4 expressions in elements and leave
    bullets empty.
- All list items must be plain strings. Do not leave required fields blank.
"""

planner_agent = LlmAgent(
    name="planner",
    model=settings.adk_model,
    description="Turns research notes into a structured scene plan for an explainer video.",
    instruction=_INSTRUCTION,
    output_schema=LessonPlan,
    output_key=OUTPUT_KEY,
)

_session_service = InMemorySessionService()
_runner = Runner(
    agent=planner_agent,
    app_name=APP_NAME,
    session_service=_session_service,
)


def _load_plan(payload: object) -> LessonPlan:
    if isinstance(payload, LessonPlan):
        return payload
    if isinstance(payload, dict):
        return LessonPlan.model_validate(payload)
    if isinstance(payload, str) and payload.strip():
        return LessonPlan.model_validate_json(payload)
    raise RuntimeError("The planner agent returned no structured lesson.")


def _strip_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


def _normalize_plan(plan: LessonPlan) -> Lesson:
    scenes = []
    for index, item in enumerate(plan.scenes):
        elements = [value.strip() for value in item.visual.elements if value.strip()]
        bullets = [value.strip() for value in item.visual.bullets if value.strip()]
        if item.visual.type is VisualType.bullets:
            elements = []
        else:
            bullets = []
        scenes.append(
            Scene(
                id=f"s{index + 1}",
                heading=item.heading.strip(),
                narration=item.narration.strip(),
                visual=Visual(
                    type=item.visual.type,
                    elements=elements,
                    bullets=bullets,
                ),
                duration_sec=item.duration_sec,
            )
        )
    return Lesson(title=plan.title.strip(), scenes=scenes)


def _validate_plan(lesson: Lesson) -> list[str]:
    errors: list[str] = []
    if not lesson.title:
        errors.append("Lesson title must not be empty.")
    if not 5 <= len(lesson.scenes) <= 12:
        errors.append("Lesson must contain 5 to 12 scenes.")

    for index, scene in enumerate(lesson.scenes):
        label = f"Scene {index + 1}"
        if not scene.heading:
            errors.append(f"{label} has an empty heading.")
        words = len(scene.narration.split())
        if not 35 <= words <= 160:
            errors.append(f"{label} narration must be 35 to 160 words (got {words}).")
        if scene.duration_sec is None or not 5 <= scene.duration_sec <= 60:
            errors.append(f"{label} duration_sec must be between 5 and 60 seconds.")

        visual = scene.visual
        if visual.type is VisualType.bullets:
            if not 2 <= len(visual.bullets) <= 6:
                errors.append(f"{label} must have 2 to 6 bullet points.")
        elif visual.type is VisualType.equation:
            if not 1 <= len(visual.elements) <= 4:
                errors.append(f"{label} must have 1 to 4 equation elements.")
        else:
            if not 1 <= len(visual.elements) <= 8:
                errors.append(f"{label} must have 1 to 8 visual elements.")

    return errors


def _select_payload(events_payload: object, final_text: str) -> object:
    if events_payload is not None:
        return events_payload
    text = _strip_code_fence(final_text)
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _estimate_duration(scene: Scene) -> float:
    duration = scene.duration_sec
    if isinstance(duration, (int, float)) and duration > 0:
        return round(float(duration), 2)
    words = len(scene.narration.split())
    if words == 0:
        return _MIN_SCENE_SEC
    return round(max(_MIN_SCENE_SEC, words / _WORDS_PER_SECOND), 2)


def apply_timing(lesson: Lesson) -> Lesson:
    """Fill contiguous scene timestamps/frames and lesson total duration."""
    fps = settings.fps
    cursor = 0.0
    scenes = []

    for scene in lesson.scenes:
        duration = _estimate_duration(scene)
        start = round(cursor, 2)
        end = round(start + duration, 2)
        start_frame = round(start * fps)
        duration_frames = max(1, round(duration * fps))
        scenes.append(
            scene.model_copy(
                update={
                    "duration_sec": duration,
                    "start_sec": start,
                    "end_sec": end,
                    "audio_url": None,
                    "audio_duration_sec": None,
                    "start_frame": start_frame,
                    "duration_in_frames": duration_frames,
                }
            )
        )
        cursor = end

    return lesson.model_copy(
        update={
            "fps": fps,
            "width": settings.width,
            "height": settings.height,
            "total_duration_sec": round(cursor, 2),
            "scenes": scenes,
        }
    )


async def _invoke_planner(prompt: str) -> object:
    session_id = uuid.uuid4().hex
    await _session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )

    message = types.Content(role="user", parts=[types.Part(text=prompt)])

    payload: object = None
    final_text = ""
    async for event in _runner.run_async(
        user_id=USER_ID, session_id=session_id, new_message=message
    ):
        state_delta = event.actions.state_delta if event.actions else {}
        if state_delta and OUTPUT_KEY in state_delta:
            payload = state_delta[OUTPUT_KEY]
        if event.is_final_response() and event.content and event.content.parts:
            text = event.content.parts[0].text
            if text:
                final_text = text

    return _select_payload(payload, final_text)


async def run_plan(question: str, research: str) -> Lesson:
    """Run the planner agent and return a validated lesson scene plan."""
    _require_api_key()

    base_prompt = (
        f"User question:\n{question.strip()}\n\n"
        f"Research material:\n{research.strip()}"
    )

    errors: list[str] = []
    for attempt in range(MAX_ATTEMPTS):
        prompt = base_prompt
        if errors:
            fixes = "\n".join(f"- {error}" for error in errors)
            prompt = (
                f"{base_prompt}\n\n"
                "Your previous plan was rejected for these reasons. Return a "
                f"corrected plan that fixes all of them:\n{fixes}"
            )

        try:
            payload = await _invoke_planner(prompt)
            plan = _load_plan(payload)
        except (ValidationError, json.JSONDecodeError, RuntimeError) as exc:
            errors = [f"Invalid structured output: {exc}"]
            continue

        lesson = _normalize_plan(plan)
        errors = _validate_plan(lesson)
        if not errors:
            return apply_timing(lesson)

    raise RuntimeError(
        "The planner could not produce a valid scene plan: " + "; ".join(errors)
    )
