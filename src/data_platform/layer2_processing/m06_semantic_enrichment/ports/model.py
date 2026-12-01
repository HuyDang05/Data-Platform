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


# --- document reading assistance (provider-neutral) ---------------------------


@dataclass(frozen=True, slots=True)
class DocumentReadingRequest:
    """One bounded question about one document; text is untrusted data."""

    organization_id: str
    request_key: str
    numbered_lines: tuple[str, ...]
    document_types: tuple[str, ...]
    topics: tuple[tuple[str, str], ...]
    claims: tuple[tuple[str, str], ...]
    rule_hints: tuple[str, ...] = ()
    want_summary: bool = True


@dataclass(frozen=True, slots=True)
class DocumentReadingResult:
    state: Literal["RESPONDED", "FAILED", "RATE_LIMITED", "QUOTA_EXHAUSTED", "UNAVAILABLE"]
    payload: dict[str, object] | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    response_checksum: str | None = None
    retry_after_seconds: float | None = None
    reason_code: str | None = None
    # Credential-free diagnostic text (exception class / HTTP status), for operators.
    detail: str | None = None


class DocumentReaderModelPort(Protocol):
    """A pinned model that reads one document and answers in a fixed JSON shape."""

    @property
    def profile_digest(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    def read_document(self, request: DocumentReadingRequest) -> DocumentReadingResult: ...


__all__ = [
    "DocumentReaderModelPort",
    "DocumentReadingRequest",
    "DocumentReadingResult",
    "ModelRequest",
    "ModelResult",
    "ModelRunnerPort",
]
