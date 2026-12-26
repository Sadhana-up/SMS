"""Minimal async email sender with a console fallback for local development."""

from __future__ import annotations

import logging
from typing import Literal

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

RESEND_API_URL = "https://api.resend.com/emails"

EmailDelivery = Literal["sent", "dev_logged", "failed"]


async def send_email(
    to: str,
    subject: str,
    text: str,
    html: str | None = None,
) -> EmailDelivery:
    if not settings.resend_api_key:
        logger.warning(
            "DEV EMAIL (Resend not configured) to=%s subject=%s body=%s",
            to,
            subject,
            text,
        )
        return "dev_logged"

    payload: dict[str, object] = {
        "from": settings.email_from,
        "to": [to],
        "subject": subject,
        "text": text,
    }
    if html:
        payload["html"] = html

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                RESEND_API_URL,
                headers={
                    "Authorization": f"Bearer {settings.resend_api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
        return "sent"
    except httpx.HTTPError as exc:
        logger.error("Email delivery failed for %s: %s", to, exc)
        return "failed"
