"""Thin async wrapper around the Google Gemini API (google-genai SDK).

Calls have a timeout, retry on temporary errors, and fall back to a second model
when the main one is overloaded. The API key lives only on the server.
"""
from __future__ import annotations

import asyncio
import logging
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

log = logging.getLogger("acadai.gemini")
T = TypeVar("T", bound=BaseModel)

DEFAULT_MESSAGE = "The AI assistant is unavailable. Try again shortly."


class GeminiError(RuntimeError):
    """Raised for any failure talking to Gemini or parsing its answer."""

    def __init__(self, message: str, user_message: str = DEFAULT_MESSAGE):
        super().__init__(message)
        self.user_message = user_message


def friendly_message(exc: Exception) -> str:
    text = str(exc).lower()
    if isinstance(exc, (asyncio.TimeoutError, TimeoutError)) or "timed out" in text or "deadline" in text:
        return "Gemini took too long to respond. Try again."
    if "api key" in text or "api_key_invalid" in text or "permission_denied" in text or "403" in text:
        return "The Gemini API key is invalid or not allowed. Check GEMINI_API_KEY in backend/.env."
    if "not found" in text or "404" in text:
        return "That Gemini model is not available. Change GEMINI_MODEL in backend/.env."
    if "503" in text or "unavailable" in text or "high demand" in text:
        return "Gemini is busy right now. Wait a moment and try again."
    if "429" in text or "resource_exhausted" in text or "quota" in text:
        return "Gemini quota or rate limit reached. Wait a minute and try again."
    if "location" in text:
        return "Gemini is not available in your region for this key."
    return DEFAULT_MESSAGE


class GeminiService:
    def __init__(
        self,
        api_key: str | None,
        model: str,
        fallback_model: str | None = None,
        timeout_seconds: float = 15.0,
    ) -> None:
        self.model = model
        self.fallback_model = fallback_model if fallback_model and fallback_model != model else None
        self.timeout = timeout_seconds
        self._client = (
            genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),  # milliseconds
            )
            if api_key
            else None
        )

    @property
    def enabled(self) -> bool:
        return self._client is not None

    async def _generate(self, **kwargs):
        """Try main model, then the fallback model, then the main model once more."""
        assert self._client is not None
        models = [self.model, self.fallback_model or self.model, self.model, self.fallback_model or self.model]
        delays = (0, 1.0, 3.0, 6.0)
        last: Exception | None = None
        for model, delay in zip(models, delays):
            if delay:
                await asyncio.sleep(delay)
            try:
                return await asyncio.wait_for(
                    self._client.aio.models.generate_content(model=model, **kwargs),
                    timeout=self.timeout + 5,  # backstop in case the SDK timeout does not fire
                )
            except Exception as exc:
                last = exc
                text = str(exc).lower()
                if "api key" in text or "permission_denied" in text or "403" in text:
                    raise  # retrying will not fix a bad key
                log.warning("Gemini attempt with %s failed: %s", model, exc or type(exc).__name__)
        assert last is not None
        raise last

    async def generate_json(self, *, system: str, prompt: str, schema: type[T]) -> T:
        """Structured output validated against a Pydantic schema."""
        try:
            response = await self._generate(
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_schema=schema,
                    temperature=0.3,
                    max_output_tokens=4096,
                ),
            )
            return schema.model_validate_json(response.text or "")
        except Exception as exc:  # SDK, network and validation errors alike
            log.warning("Gemini JSON call failed: %r", exc)
            raise GeminiError(str(exc), friendly_message(exc)) from exc

    async def chat(self, *, system: str, history: list[tuple[str, str]], message: str) -> str:
        """Multi-turn chat. `history` is [(role, text)] with role in {"user", "assistant"}."""
        contents = [
            types.Content(
                role="user" if role == "user" else "model",
                parts=[types.Part(text=text)],
            )
            for role, text in history
        ]
        contents.append(types.Content(role="user", parts=[types.Part(text=message)]))
        try:
            response = await self._generate(
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.5,
                    max_output_tokens=2048,
                ),
            )
        except Exception as exc:
            log.warning("Gemini chat call failed: %r", exc)
            raise GeminiError(str(exc), friendly_message(exc)) from exc
        text = (response.text or "").strip()
        if not text:
            raise GeminiError("Gemini returned an empty response")
        return text