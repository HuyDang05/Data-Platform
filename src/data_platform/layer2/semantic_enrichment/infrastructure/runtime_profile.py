"""Strict operator-supplied M06 model runtime profile loading."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..ports.policies import ModelProfile


class M06RuntimeProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    organization_id: str = Field(min_length=1, max_length=64)
    profile_id: str = Field(min_length=1, max_length=128)
    provider: str = Field(min_length=1, max_length=128)
    protocol: Literal["DATA_PLATFORM_MODEL_GATEWAY_V1"]
    endpoint: str
    allowed_hosts: tuple[str, ...] = Field(min_length=1)
    secret_root: Path
    secret_ref: Path
    model_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    tokenizer_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    context_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    policy_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    schema_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    calibration_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    timeout_seconds: int = Field(ge=1, le=60)
    cost_ceiling_microunits: int = Field(gt=0)
    input_token_limit: int = Field(gt=0, le=65536)
    output_token_limit: int = Field(gt=0, le=8192)
    maximum_calls: int = Field(ge=1, le=4)
    enabled_modes: tuple[Literal["SINGLE_AGENT", "MULTI_AGENT_BOUNDED"], ...] = Field(min_length=1)
    config_digest: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def secure_binding(self) -> Self:
        endpoint = urlparse(self.endpoint)
        if endpoint.scheme != "https" or endpoint.hostname not in self.allowed_hosts:
            raise ValueError("M06 endpoint must be HTTPS and explicitly allowlisted")
        secret_root = self.secret_root.resolve()
        secret_ref = self.secret_ref.resolve()
        if not secret_ref.is_relative_to(secret_root):
            raise ValueError("M06 secret_ref must be inside secret_root")
        if not secret_ref.is_file() or secret_ref.stat().st_size <= 0:
            raise ValueError("M06 secret_ref must identify a non-empty file")
        if len(set(self.enabled_modes)) != len(self.enabled_modes):
            raise ValueError("M06 enabled_modes must be unique")
        return self

    def as_model_profile(self) -> ModelProfile:
        return ModelProfile(
            organization_id=self.organization_id,
            profile_id=self.profile_id,
            provider=self.provider,
            endpoint=self.endpoint,
            secret_ref=str(self.secret_ref.resolve()),
            model_digest=self.model_digest,
            tokenizer_digest=self.tokenizer_digest,
            prompt_digest=self.prompt_digest,
            timeout_seconds=self.timeout_seconds,
            cost_ceiling_microunits=self.cost_ceiling_microunits,
            allow_external=True,
        )


def load_m06_runtime_profile(path: Path, *, expected_digest: str) -> M06RuntimeProfile:
    payload = path.read_bytes()
    actual_digest = sha256(payload).hexdigest()
    if actual_digest != expected_digest:
        raise ValueError("M06 runtime profile file digest mismatch")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("M06 runtime profile must be a JSON object")
    data["config_digest"] = actual_digest
    return M06RuntimeProfile.model_validate(data)


__all__ = ["M06RuntimeProfile", "load_m06_runtime_profile"]
