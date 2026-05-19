"""Thin client for the MiMo OpenAI-compatible chat-completions endpoint."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any

import httpx


DEFAULT_BASE_URL = os.environ.get("PRPILOT_MIMO_URL", "http://localhost:20128/v1")
DEFAULT_API_KEY = os.environ.get("PRPILOT_MIMO_KEY", "bagol")
DEFAULT_MODEL = os.environ.get("PRPILOT_MIMO_MODEL", "xmtp/mimo-v2.5-pro")


@dataclass
class MimoResponse:
    content: str
    finish_reason: str
    prompt_tokens: int
    completion_tokens: int
    reasoning_tokens: int
    raw: dict[str, Any] = field(default_factory=dict)


class MimoClient:
    """Minimal synchronous client for MiMo chat completions.

    The endpoint is OpenAI-compatible. We default to non-streaming because the
    SSE chunks from a reasoning model add complexity without benefit for the
    review pipeline, which is gather-then-render.
    """

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        api_key: str = DEFAULT_API_KEY,
        model: str = DEFAULT_MODEL,
        timeout: float = 180.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self._client = httpx.Client(
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )

    # ------------------------------------------------------------------ core
    def chat(
        self,
        messages: list[dict[str, str]],
        *,
        max_tokens: int = 3000,
        temperature: float = 0.2,
        retry_on_length: bool = True,
    ) -> MimoResponse:
        """Send a chat-completion request and return the parsed response.

        MiMo is a reasoning model — it consumes ~30+ tokens on reasoning per
        call before producing visible content. If finish_reason is "length"
        and content is empty we transparently retry once with a higher cap.
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        result = self._post(payload)

        if (
            retry_on_length
            and result.finish_reason == "length"
            and not result.content.strip()
        ):
            payload["max_tokens"] = max(max_tokens * 2, 4000)
            result = self._post(payload)

        return result

    # ----------------------------------------------------------------- inner
    def _post(self, payload: dict[str, Any]) -> MimoResponse:
        url = f"{self.base_url}/chat/completions"
        resp = self._client.post(url, content=json.dumps(payload))
        resp.raise_for_status()
        data = resp.json()

        choice = data["choices"][0]
        message = choice.get("message") or {}
        content = message.get("content") or ""
        finish_reason = choice.get("finish_reason", "")

        usage = data.get("usage") or {}
        details = usage.get("completion_tokens_details") or {}

        return MimoResponse(
            content=content,
            finish_reason=finish_reason,
            prompt_tokens=int(usage.get("prompt_tokens", 0)),
            completion_tokens=int(usage.get("completion_tokens", 0)),
            reasoning_tokens=int(details.get("reasoning_tokens", 0)),
            raw=data,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "MimoClient":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()
