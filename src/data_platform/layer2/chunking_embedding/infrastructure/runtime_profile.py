"""Strict operator-supplied M07 real-embedding profile loading."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..domain.policies import EmbeddingProfile, ExecutionKind


def _file_digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


class M07RuntimeProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    organization_id: str = Field(min_length=1, max_length=64)
    profile_id: str = Field(min_length=1, max_length=128)
    profile_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    provider_id: str = Field(min_length=1, max_length=128)
    protocol: Literal["DATA_PLATFORM_MODEL_GATEWAY_V1"]
    endpoint: str
    allowed_hosts: tuple[str, ...] = Field(min_length=1)
    secret_root: Path
    secret_ref: Path
    model_id: str = Field(min_length=1, max_length=256)
    model_revision: str = Field(min_length=1, max_length=256)
    model_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    tokenizer_artifact: Path
    tokenizer_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    runtime_artifact: Path
    runtime_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    dimension: int = Field(gt=0, le=65536)
    model_token_limit: int = Field(gt=0, le=1048576)
    max_batch_items: int = Field(gt=0, le=32)
    max_batch_tokens: int = Field(gt=0)
    max_batch_bytes: int = Field(gt=0, le=4194304)
    timeout_seconds: int = Field(ge=1, le=60)
    normalization: Literal["L2"]
    dtype: Literal["FLOAT32_LE"]
    access_policy_root: str = Field(pattern=r"^[0-9a-f]{64}$")
    config_digest: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def secure_binding(self) -> Self:
        endpoint = urlparse(self.endpoint)
        if endpoint.scheme != "https" or endpoint.hostname not in self.allowed_hosts:
            raise ValueError("M07 endpoint must be HTTPS and explicitly allowlisted")
        secret_root = self.secret_root.resolve()
        secret_ref = self.secret_ref.resolve()
        if not secret_ref.is_relative_to(secret_root):
            raise ValueError("M07 secret_ref must be inside secret_root")
        if not secret_ref.is_file() or secret_ref.stat().st_size <= 0:
            raise ValueError("M07 secret_ref must identify a non-empty file")
        for label, path, expected in (
            ("tokenizer", self.tokenizer_artifact, self.tokenizer_digest),
            ("runtime", self.runtime_artifact, self.runtime_digest),
        ):
            if not path.is_file():
                raise ValueError(f"M07 {label} artifact does not exist")
            if _file_digest(path) != expected:
                raise ValueError(f"M07 {label} artifact digest mismatch")
        return self

    def as_embedding_profile(self) -> EmbeddingProfile:
        return EmbeddingProfile(
            profile_root=self.profile_root,
            provider_id=self.provider_id,
            model_id=self.model_id,
            tokenizer_root=self.tokenizer_digest,
            dimension=self.dimension,
            model_token_limit=self.model_token_limit,
            fingerprint=self.profile_root,
            execution_kind=ExecutionKind.REAL_MODEL,
            model_revision=self.model_revision,
            model_digest=self.model_digest,
            external=True,
            max_batch_items=self.max_batch_items,
            max_batch_tokens=self.max_batch_tokens,
            max_batch_bytes=self.max_batch_bytes,
        )


def load_m07_runtime_profile(path: Path, *, expected_digest: str) -> M07RuntimeProfile:
    payload = path.read_bytes()
    actual_digest = sha256(payload).hexdigest()
    if actual_digest != expected_digest:
        raise ValueError("M07 runtime profile file digest mismatch")
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError("M07 runtime profile must be a JSON object")
    data["config_digest"] = actual_digest
    return M07RuntimeProfile.model_validate(data)


__all__ = ["M07RuntimeProfile", "load_m07_runtime_profile"]
