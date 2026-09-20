"""OpenAI-compatible JSON-object client via httpx (no vendor SDK, no tools)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import httpx

from data_platform.layer1.contracts.errors import ClassificationContractError, Layer1V5ErrorCode

OPENAI_COMPATIBLE_PROFILE = "llm.openai-compatible.v1"


class OpenAiCompatibleLlmClassifier:
    profile_id = OPENAI_COMPATIBLE_PROFILE

    def __init__(
        self,
        *,
        base_url: str | None,
        api_key: str | None = None,
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 30.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = (base_url or "").rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout_seconds
        self._transport = transport

    def is_enabled(self) -> bool:
        return bool(self._base_url)

    def complete(self, prompt: Mapping[str, object]) -> Mapping[str, object]:
        if not self.is_enabled():
            raise ClassificationContractError(
                Layer1V5ErrorCode.LLM_UNAVAILABLE,
                "LLM base URL is not configured",
            )
        payload: dict[str, Any] = {
            "model": self._model,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": str(
                        prompt.get("instructions")
                        or "Return a JSON object of classification claims."
                    ),
                },
                {"role": "user", "content": json.dumps(dict(prompt), default=str)},
            ],
        }
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(
                    f"{self._base_url}/v1/chat/completions",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                body = response.json()
        except httpx.TimeoutException as exc:
            raise ClassificationContractError(
                Layer1V5ErrorCode.LLM_TIMEOUT,
                "LLM request timed out",
            ) from exc
        except httpx.HTTPError as exc:
            raise ClassificationContractError(
                Layer1V5ErrorCode.LLM_UNAVAILABLE,
                "LLM HTTP request failed",
            ) from exc
        content = body["choices"][0]["message"]["content"]
        if isinstance(content, Mapping):
            return dict(content)
        parsed = json.loads(content)
        if not isinstance(parsed, Mapping):
            raise ClassificationContractError(
                Layer1V5ErrorCode.LLM_OUTPUT_INVALID,
                "LLM content is not a JSON object",
            )
        return dict(parsed)
