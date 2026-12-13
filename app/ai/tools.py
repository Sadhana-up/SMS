"""Tools the researcher agent can call while building an explanation."""

from __future__ import annotations

from typing import Any

_TOPIC_NOTES: dict[str, dict[str, Any]] = {
    "machine learning": {
        "definition": (
            "Machine learning is a branch of artificial intelligence where a system "
            "learns patterns from data instead of being given explicit rules."
        ),
        "key_points": [
            "Models improve by seeing many examples.",
            "Training data shapes what the model can recognise.",
            "Predictions are patterns, not guaranteed facts.",
        ],
        "examples": [
            "Spam filters learning from labelled emails.",
            "Recommendation systems learning from past choices.",
        ],
    },
    "photosynthesis": {
        "definition": (
            "Photosynthesis is the process plants use to turn light energy into "
            "chemical energy stored in sugar."
        ),
        "key_points": [
            "Chlorophyll captures sunlight.",
            "Water and carbon dioxide are the raw inputs.",
            "Oxygen and glucose are produced.",
        ],
        "examples": [
            "Leaves acting as tiny solar panels.",
            "Plants releasing oxygen during the day.",
        ],
    },
    "neural network": {
        "definition": (
            "A neural network is a layered set of weighted connections that "
            "transforms inputs into outputs and adjusts the weights during training."
        ),
        "key_points": [
            "Layers of simple units stack into complex behaviour.",
            "Weights are tuned by minimising error.",
            "Deep networks add many hidden layers.",
        ],
        "examples": [
            "Image classifiers recognising objects.",
            "Language models predicting the next token.",
        ],
    },
}


def lookup_reference_notes(topic: str) -> dict[str, Any]:
    """Look up curated reference notes for a topic.

    Call this when the user asks about a concrete concept and you want an
    accurate definition, key points, and examples before writing. If the
    topic is not in the library, fall back to your own general knowledge.

    Args:
        topic (str): The concept to look up, e.g. "machine learning".

    Returns:
        dict: On success, ``{"status": "success", "topic": ..., "notes": ...}``.
        Otherwise ``{"status": "not_found", "topic": ..., "hint": ...}``.
    """
    key = topic.strip().lower().rstrip("?.")
    notes = _TOPIC_NOTES.get(key)
    if notes is None:
        return {
            "status": "not_found",
            "topic": topic,
            "hint": (
                "No curated notes for this topic. Use your general knowledge and keep "
                "claims general and accurate."
            ),
        }
    return {"status": "success", "topic": topic, "notes": notes}
