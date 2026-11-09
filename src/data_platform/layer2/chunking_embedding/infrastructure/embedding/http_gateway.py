"""Pinned M07 gateway adapter for real tokenizer and embedding inference."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx

from ...domain.embeddings import EmbeddingResponseItem, ItemResultState
from ...ports.embedding import ProviderBatch, ProviderCapability, ProviderResponse
from ...ports.tokenizer import Tokenization
from ..runtime_profile import M07RuntimeProfile


class HttpModelGateway:
    execution_kind = "REAL_MODEL"

    def __init__(
        self,
        profile: M07RuntimeProfile,
        resolve_text: Callable[[str], str],
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._profile = profile
        self._resolve_text = resolve_text
        self._transport = transport
        self.fingerprint = profile.profile_root
        self._responses: dict[str, ProviderResponse] = {}

    def capability(self) -> ProviderCapability:
        return ProviderCapability(True, self.execution_kind, self.fingerprint)

    def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        token = self._profile.secret_ref.read_text(encoding="utf-8").strip()
        if not token:
            raise ValueError("M07 secret file is empty")
        with httpx.Client(
            timeout=self._profile.timeout_seconds,
            transport=self._transport,
        ) as client:
            response = client.post(
                self._profile.endpoint,
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
        if not isinstance(data, dict):
            raise ValueError("model gateway response must be an object")
        return data

    def tokenize(self, text: str, *, add_special_tokens: bool = False) -> Tokenization:
        data = self._post(
            {
                "operation": "tokenize",
                "model_id": self._profile.model_id,
                "model_revision": self._profile.model_revision,
                "text": text,
                "add_special_tokens": add_special_tokens,
            }
        )
        if data.get("tokenizer_fingerprint") != self._profile.tokenizer_digest:
            raise ValueError("model gateway tokenizer fingerprint mismatch")
        token_ids = data.get("token_ids")
        offsets = data.get("codepoint_offsets")
        if not isinstance(token_ids, list) or not isinstance(offsets, list):
            raise ValueError("model gateway returned an invalid tokenization")
        return Tokenization(
            tuple(int(value) for value in token_ids),
            tuple((int(item[0]), int(item[1])) for item in offsets),
            self._profile.tokenizer_digest,
        )

    def embed(self, batch: ProviderBatch) -> ProviderResponse:
        if batch.profile_fingerprint != self.fingerprint:
            raise ValueError("M07 gateway profile fingerprint mismatch")
        data = self._post(
            {
                "operation": "embed",
                "model_id": self._profile.model_id,
                "model_revision": self._profile.model_revision,
                "items": [
                    {
                        "item_id": item.item_id,
                        "input_hash": item.input_hash,
                        "text": self._resolve_text(item.input_hash),
                    }
                    for item in batch.items
                ],
            }
        )
        if data.get("profile_fingerprint") != self.fingerprint:
            raise ValueError("model gateway embedding fingerprint mismatch")
        raw_vectors = data.get("vectors")
        if not isinstance(raw_vectors, list):
            raise ValueError("model gateway returned an invalid vector envelope")
        items: list[EmbeddingResponseItem] = []
        for item in raw_vectors:
            if not isinstance(item, dict) or not isinstance(item.get("values"), list):
                raise ValueError("model gateway returned an invalid vector item")
            items.append(
                EmbeddingResponseItem(
                    str(item.get("item_id", "")),
                    ItemResultState.VECTOR,
                    tuple(float(value) for value in item["values"]),
                )
            )
        result = ProviderResponse(batch.request_id, self.fingerprint, tuple(items))
        self._responses[batch.request_id] = result
        return result

    def reconcile(self, request_id: str) -> ProviderResponse | None:
        return self._responses.get(request_id)


__all__ = ["HttpModelGateway"]
