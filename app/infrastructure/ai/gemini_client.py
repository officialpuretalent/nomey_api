"""
Gemini API client — server-side, with proper error taxonomy.

Key improvements over the Flutter client:
- Typed exception hierarchy (not a single catch-all)
- API key is a server secret, never exposed to the mobile client
- Rate limit detection with backoff separate from network errors
- Async-first (httpx)
"""

from __future__ import annotations
import asyncio
import logging
from typing import Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


# ---------------------------------------------------------------------------
# Typed exception hierarchy — callers can handle specific failure modes
# ---------------------------------------------------------------------------


class GeminiError(Exception):
    """Base class for all Gemini errors."""


class GeminiRateLimitError(GeminiError):
    """HTTP 429 — back off and retry with larger delay."""


class GeminiAuthError(GeminiError):
    """HTTP 401/403 — API key is wrong or missing. Do NOT retry."""


class GeminiInvalidResponseError(GeminiError):
    """Model returned a response that couldn't be parsed as expected JSON."""


class GeminiTimeoutError(GeminiError):
    """Request exceeded timeout. May retry with backoff."""


class GeminiServerError(GeminiError):
    """HTTP 5xx — transient server-side error."""


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class GeminiClient:
    def __init__(self) -> None:
        settings = get_settings()
        self._api_key = settings.gemini_api_key
        self._model = settings.gemini_model
        self._timeout = settings.ai_timeout_seconds
        self._max_retries = settings.ai_max_retries

    async def generate(
        self,
        system_prompt: str,
        messages: list[dict],
        *,
        temperature: float = 0.0,
        image_base64: Optional[str] = None,
        image_mime_type: Optional[str] = None,
    ) -> str:
        """
        Send a non-streaming request and return the text response.
        Retries on rate limits and 5xx errors with exponential backoff.
        Does NOT retry on auth errors or malformed requests.
        """
        contents = _build_contents(messages, image_base64, image_mime_type)
        body = _build_body(system_prompt, contents, temperature)
        url = f"{_BASE_URL}/{self._model}:generateContent?key={self._api_key}"

        last_exc: Optional[GeminiError] = None
        async with httpx.AsyncClient(timeout=self._timeout) as client:
            for attempt in range(self._max_retries):
                try:
                    response = await client.post(
                        url,
                        json=body,
                        headers={"Content-Type": "application/json"},
                    )

                    if response.status_code == 200:
                        return _extract_text(response.json())

                    if response.status_code == 429:
                        delay = 2 ** attempt
                        logger.warning("Gemini rate limit hit, retrying in %ds", delay)
                        last_exc = GeminiRateLimitError(
                            f"Rate limit exceeded (attempt {attempt + 1})"
                        )
                        await asyncio.sleep(delay)
                        continue

                    if response.status_code in (401, 403):
                        raise GeminiAuthError(
                            f"Authentication failed: {response.status_code}"
                        )

                    if response.status_code >= 500:
                        delay = 2 ** attempt
                        logger.warning(
                            "Gemini server error %d, retrying in %ds",
                            response.status_code,
                            delay,
                        )
                        last_exc = GeminiServerError(
                            f"Server error {response.status_code}: {response.text}"
                        )
                        await asyncio.sleep(delay)
                        continue

                    raise GeminiServerError(
                        f"Unexpected status {response.status_code}: {response.text}"
                    )

                except httpx.TimeoutException as exc:
                    delay = 2 ** attempt
                    logger.warning("Gemini timeout on attempt %d", attempt + 1)
                    last_exc = GeminiTimeoutError(str(exc))
                    if attempt < self._max_retries - 1:
                        await asyncio.sleep(delay)

        raise last_exc or GeminiError("Failed after all retries")


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _build_contents(
    messages: list[dict],
    image_base64: Optional[str],
    image_mime_type: Optional[str],
) -> list[dict]:
    contents: list[dict] = []
    for msg in messages:
        role = "model" if msg["role"] == "assistant" else "user"
        content = msg["content"]
        parts: list[dict] = [{"text": content}] if isinstance(content, str) else []
        if parts:
            contents.append({"role": role, "parts": parts})

    if image_base64:
        image_part = {
            "inline_data": {
                "mime_type": image_mime_type or "image/jpeg",
                "data": image_base64,
            }
        }
        if contents and contents[-1]["role"] == "user":
            contents[-1]["parts"].append(image_part)
        else:
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {"text": "Please analyse this receipt or invoice."},
                        image_part,
                    ],
                }
            )
    return contents


def _build_body(
    system_prompt: str,
    contents: list[dict],
    temperature: float,
) -> dict:
    body: dict = {
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json",
        },
    }
    if system_prompt:
        body["system_instruction"] = {"parts": [{"text": system_prompt}]}
    return body


def _extract_text(data: dict) -> str:
    try:
        candidates = data["candidates"]
        parts = candidates[0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts)
    except (KeyError, IndexError, TypeError) as exc:
        raise GeminiInvalidResponseError(
            f"Could not extract text from Gemini response: {exc}\nRaw: {data}"
        ) from exc
