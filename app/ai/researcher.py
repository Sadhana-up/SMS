"""Step 2: Google ADK researcher agent.

Given a user question the agent:
- understands the question,
- calls reference tools when they are useful,
- writes an accurate educational explanation,
- drafts narration text.

The result is plain text on purpose: tools and ``output_schema`` do not mix,
so structured scene JSON is left to the planner in step 3.
"""

from __future__ import annotations

import os
import uuid

from dotenv import load_dotenv
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.ai.tools import lookup_reference_notes
from app.config import settings

load_dotenv()

# ADK uses the Gemini API key path unless this is explicitly enabled.
os.environ.setdefault("GOOGLE_GENAI_USE_ENTERPRISE", "False")

APP_NAME = "crx-researcher"
USER_ID = "local-user"
OUTPUT_KEY = "research"

_INSTRUCTION = """You are the research step of an educational video generator.

You receive a user's question. Your job is to understand it and produce material
for a short explainer video aimed at a curious general audience.

Guidelines:
- Call the `lookup_reference_notes` tool when the question names a concrete
  concept that the tool may cover. Use the notes when they are returned.
- If the tool has nothing, rely on your own knowledge and keep claims accurate
  and general. Never invent specific statistics or citations.
- Explain the idea clearly and simply, then write narration that sounds natural
  when spoken aloud (short sentences, no markdown, no bullet symbols).
- Narration is what the voice actor reads; it should stand on its own.

Respond in exactly this plain-text format and nothing else:

EXPLANATION:
<a clear, accurate, plain-language explanation>

NARRATION:
<spoken narration, 60-150 words>
"""

researcher_agent = LlmAgent(
    name="researcher",
    model=settings.adk_model,
    description="Explains a topic accurately and drafts narration for an educational video.",
    instruction=_INSTRUCTION,
    tools=[lookup_reference_notes],
    output_key=OUTPUT_KEY,
)

_session_service = InMemorySessionService()
_runner = Runner(
    agent=researcher_agent,
    app_name=APP_NAME,
    session_service=_session_service,
)


def _require_api_key() -> None:
    if not os.environ.get("GOOGLE_API_KEY"):
        raise RuntimeError(
            "GOOGLE_API_KEY is not set. Add it to .env (see .env.example) to run the "
            "ADK researcher."
        )


async def run_research(question: str) -> str:
    """Run the researcher agent for one question and return its text output."""
    _require_api_key()

    session_id = uuid.uuid4().hex
    await _session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )

    message = types.Content(role="user", parts=[types.Part(text=question.strip())])

    text = ""
    async for event in _runner.run_async(
        user_id=USER_ID, session_id=session_id, new_message=message
    ):
        if event.is_final_response() and event.content and event.content.parts:
            text = event.content.parts[0].text or ""

    if not text.strip():
        raise RuntimeError("The researcher agent returned an empty response.")
    return text.strip()
