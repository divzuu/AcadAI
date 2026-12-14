"""Async adapter for the locally hosted, fine-tuned AcadAI model."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import TypeVar

import httpx
from pydantic import BaseModel, ValidationError

log = logging.getLogger("acadai.ollama")
T = TypeVar("T", bound=BaseModel)


class OllamaError(RuntimeError):
    """Inference service or output validation failure."""


class OllamaTimeoutError(OllamaError):
    """Ollama did not respond before the request deadline."""


class OllamaService:
    def __init__(self, *, client: httpx.AsyncClient, base_url: str, model: str,
                 timeout_seconds: float = 120, num_ctx: int = 8192,
                 num_predict: int = 1024, token: str | None = None,
                 think: bool | None = False, keep_alive: str = "15m") -> None:
        self.client = client
        self.base_url = base_url.rstrip("/")
        self.model = model.strip()
        self.timeout = timeout_seconds
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.headers = {"Authorization": f"Bearer {token}"} if token else {}
        self.think = think
        self.keep_alive = keep_alive
        self.http_timeout = httpx.Timeout(timeout_seconds, connect=min(5, timeout_seconds))

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.model)

    async def ready(self) -> bool:
        if not self.enabled:
            return False
        try:
            async with asyncio.timeout(5):
                response = await self.client.get(f"{self.base_url}/api/tags", headers=self.headers, timeout=5)
                response.raise_for_status()
                expected = self.model if ":" in self.model.rsplit("/", 1)[-1] else f"{self.model}:latest"
                return any(m.get("name") == expected or m.get("model") == expected
                           for m in response.json().get("models", []))
        except (httpx.HTTPError, ValueError, TypeError, AttributeError, TimeoutError):
            return False

    async def _generate(
        self, messages: list[dict[str, str]], *, schema: dict | None = None,
        timeout_seconds: float | None = None, num_predict: int | None = None,
    ) -> str:
        timeout = min(self.timeout, timeout_seconds) if timeout_seconds is not None else self.timeout
        output_limit = self.num_predict if num_predict is None else min(self.num_predict, num_predict)
        if schema is not None:
            output_limit = max(output_limit, 2048)
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {"temperature": 0 if schema is not None else 0.3,
                        "seed": 42, "num_ctx": self.num_ctx,
                        "num_predict": output_limit},
        }
        if self.think is not None:
            payload["think"] = self.think
        if schema is not None:
            payload["format"] = schema
        try:
            async with asyncio.timeout(timeout):
                response = await self.client.post(f"{self.base_url}/api/chat", json=payload,
                                                  headers=self.headers, timeout=self.http_timeout)
                response.raise_for_status()
                data = response.json()
                if data.get("done") is not True or data.get("done_reason") == "length":
                    raise OllamaError("Model output was incomplete; check context and output limits.")
                content = data["message"]["content"]
                if not isinstance(content, str) or not content.strip():
                    raise OllamaError("Model returned an empty response.")
                return content.strip()
        except (httpx.TimeoutException, TimeoutError) as exc:
            log.warning("Ollama timed out: %s (request limit %gs)", type(exc).__name__, timeout)
            raise OllamaTimeoutError("Ollama timed out.") from exc
        except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError) as exc:
            # Never log prompts, student data, credentials, or remote response bodies.
            log.warning("Ollama request failed: %s", type(exc).__name__)
            raise OllamaError("Ollama inference failed.") from exc

    async def chat(
        self, *, system: str, history: list[tuple[str, str]], message: str,
        timeout_seconds: float | None = None, num_predict: int | None = None,
    ) -> str:
        messages = [{"role": "system", "content": system}]
        messages.extend({"role": role, "content": text} for role, text in history if role in {"user", "assistant"})
        messages.append({"role": "user", "content": message})
        return await self._generate(messages, timeout_seconds=timeout_seconds, num_predict=num_predict)

    async def generate_json(self, *, system: str, prompt: str, schema: type[T]) -> T:
        definition = schema.model_json_schema()
        schema_text = json.dumps(definition, separators=(",", ":"))
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": f"{prompt}\nReturn only JSON matching this schema:\n{schema_text}"},
        ]
        text = await self._generate(messages, schema=definition)
        try:
            return schema.model_validate_json(text)
        except ValidationError as exc:
            log.warning("Ollama structured response failed validation")
            raise OllamaError("Invalid structured response.") from exc
