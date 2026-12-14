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

from app.ai.researcher import _require_api_key
from app.config import settings
from app.models import Lesson

load_dotenv()

os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "False")

APP_NAME = "crx-planner"
USER_ID = "local-user"
OUTPUT_KEY = "lesson"

_INSTRUCTION = """You are the scene-planning step of an educational video generator.

You receive a user's question and research material containing an explanation
and spoken narration. Turn it into a short storyboard for an animated explainer
video.

Guidelines:
- Produce 3 to 5 scenes that flow in a clear teaching order: hook, core idea,
  concrete example or diagram, and a short recap.
- Keep narration natural when spoken aloud. Short sentences, no markdown, no
  bullet symbols. Base it on the narration in the research material.
- Use scene ids "s1", "s2", ... in order.
- Choose a visual type for each scene:
  - "title": for the opening scene; put the topic or short title in elements.
  - "bullets": for 2-4 concise points; put them in bullets.
  - "diagram": for a simple sequence or relationship; put 2-5 labels in elements.
  - "equation": only when a formula is central; put the expression in elements.
- Only fill the visual field that matches the chosen type. Keep labels short.
- Leave audio_url, audio_duration_sec, and duration_in_frames unset.
- Set title to a short, descriptive lesson title.
"""

planner_agent = LlmAgent(
    name="planner",
    model=settings.adk_model,
    description="Turns research notes into a structured scene plan for an explainer video.",
    instruction=_INSTRUCTION,
    output_schema=Lesson,
    output_key=OUTPUT_KEY,
)

_session_service = InMemorySessionService()
_runner = Runner(
    agent=planner_agent,
    app_name=APP_NAME,
    session_service=_session_service,
)


def _load_lesson(payload: object) -> Lesson:
    if isinstance(payload, Lesson):
        return payload
    if isinstance(payload, dict):
        return Lesson.model_validate(payload)
    if isinstance(payload, str) and payload.strip():
        return Lesson.model_validate_json(payload)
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


async def run_plan(question: str, research: str) -> Lesson:
    """Run the planner agent and return a validated lesson scene plan."""
    _require_api_key()

    session_id = uuid.uuid4().hex
    await _session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )

    prompt = (
        f"User question:\n{question.strip()}\n\n"
        f"Research material:\n{research.strip()}"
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

    if payload is None and final_text.strip():
        try:
            payload = json.loads(_strip_code_fence(final_text))
        except json.JSONDecodeError:
            payload = _strip_code_fence(final_text)

    lesson = _load_lesson(payload)

    scenes = [
        scene.model_copy(
            update={
                "audio_url": None,
                "audio_duration_sec": None,
                "duration_in_frames": None,
            }
        )
        for scene in lesson.scenes
    ]
    return lesson.model_copy(
        update={
            "fps": settings.fps,
            "width": settings.width,
            "height": settings.height,
            "scenes": scenes,
        }
    )
