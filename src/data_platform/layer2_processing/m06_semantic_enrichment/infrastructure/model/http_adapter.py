"""Pinned HTTP model adapter with a hard sixty-second deadline."""

from collections.abc import Callable
from hashlib import sha256
from typing import Any

import httpx

from data_platform.layer2_processing.m06_semantic_enrichment.ports.model import (
    ModelRequest,
    ModelResult,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.policies import ModelProfile


class HttpModelAdapter:
    def __init__(
        self,
        profile: ModelProfile,
        resolve_secret: Callable[[str], str],
        stage_response: Callable[[str, bytes, str], str],
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        if profile.timeout_seconds > 60:
            raise ValueError("model deadline cannot exceed sixty seconds")
        self._profile, self._resolve_secret, self._stage = profile, resolve_secret, stage_response
        self._transport = transport
        self._results: dict[str, ModelResult] = {}

    def run(self, request: ModelRequest) -> ModelResult:
        prior = self._results.get(request.request_key)
        if prior is not None:
            return prior
        if request.organization_id != self._profile.organization_id:
            raise PermissionError("model profile organization mismatch")
        if request.profile_digest != self._profile.model_digest:
            raise ValueError("model request profile digest mismatch")
        headers = {
            "Authorization": f"Bearer {self._resolve_secret(self._profile.secret_ref)}",
            "Idempotency-Key": request.request_key,
        }
        payload: dict[str, Any] = {
            "model_digest": self._profile.model_digest,
            "tokenizer_digest": self._profile.tokenizer_digest,
            "prompt_digest": self._profile.prompt_digest,
            "masked_context_ref": request.masked_context_ref,
            "masked_context_checksum": request.masked_context_checksum,
            "evidence_refs": request.evidence_refs,
            "policy_refs": request.policy_refs,
            "max_input_tokens": request.input_token_limit,
            "max_output_tokens": request.output_token_limit,
        }
        try:
            with httpx.Client(
                timeout=min(self._profile.timeout_seconds, 60), transport=self._transport
            ) as client:
                response = client.post(self._profile.endpoint, headers=headers, json=payload)
                response.raise_for_status()
                body = response.content
                checksum = sha256(body).hexdigest()
                response_ref = self._stage(request.organization_id, body, checksum)
                data = response.json()
                input_tokens = int(data.get("input_tokens", 0))
                output_tokens = int(data.get("output_tokens", 0))
                cost_microunits = int(data.get("cost_microunits", 0))
                if input_tokens < 0 or input_tokens > request.input_token_limit:
                    raise ValueError("provider input usage exceeds the request budget")
                if output_tokens < 0 or output_tokens > request.output_token_limit:
                    raise ValueError("provider output usage exceeds the request budget")
                if cost_microunits < 0 or cost_microunits > self._profile.cost_ceiling_microunits:
                    raise ValueError("provider cost usage exceeds the profile budget")
                result = ModelResult(
                    request_key=request.request_key,
                    state="RESPONDED",
                    response_ref=response_ref,
                    response_checksum=checksum,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_microunits=cost_microunits,
                )
        except (httpx.TimeoutException, httpx.TransportError):
            result = ModelResult(
                request.request_key,
                "UNCERTAIN",
                None,
                None,
                0,
                0,
                self._profile.cost_ceiling_microunits,
                "PROVIDER_OUTCOME_UNCERTAIN",
            )
        except httpx.HTTPStatusError:
            result = ModelResult(
                request.request_key, "FAILED", None, None, 0, 0, 0, "PROVIDER_REJECTED"
            )
        self._results[request.request_key] = result
        return result

    def reconcile(self, request_key: str) -> ModelResult | None:
        return self._results.get(request_key)
