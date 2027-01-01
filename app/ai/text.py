from __future__ import annotations

from typing import Any


def response_text(event: Any) -> str:
    """Return concatenated text from a response event, skipping thought parts."""
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    chunks: list[str] = []
    for part in parts:
        text = getattr(part, "text", None)
        if text and not getattr(part, "thought", False):
            chunks.append(text)
    return "".join(chunks)
