"""Provider-neutral bounded model runner port."""

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class ModelRequest:
    organization_id: str
    request_key: str
    generation: int
    profile_digest: str
    masked_context_ref: str
    masked_context_checksum: str
    evidence_refs: tuple[str, ...]
    policy_refs: tuple[str, ...]
    input_token_limit: int = 4096
    output_token_limit: int = 1024


@dataclass(frozen=True, slots=True)
class ModelResult:
    request_key: str
    state: Literal["RESPONDED", "FAILED", "UNCERTAIN"]
    response_ref: str | None
    response_checksum: str | None
    input_tokens: int
    output_tokens: int
    cost_microunits: int
    reason_code: str | None = None


class ModelRunnerPort(Protocol):
    def run(self, request: ModelRequest) -> ModelResult: ...
    def reconcile(self, request_key: str) -> ModelResult | None: ...


__all__ = ["ModelRequest", "ModelResult", "ModelRunnerPort"]
