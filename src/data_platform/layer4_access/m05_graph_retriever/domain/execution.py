"""Ephemeral terminal execution values for one graph step."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from .candidates import GraphCandidate
from .errors import ReasonCode


class ResultStatus(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    NO_MATCH = "NO_MATCH"
    DENIED = "DENIED"
    NOT_READY = "NOT_READY"
    FAILED = "FAILED"
    UNSUPPORTED_RELATION_PATH = "UNSUPPORTED_RELATION_PATH"
    POLICY_FILTER_UNSUPPORTED = "POLICY_FILTER_UNSUPPORTED"
    VISIBILITY_MISMATCH = "VISIBILITY_MISMATCH"
    TENANT_MISMATCH = "TENANT_MISMATCH"
    INTEGRITY_MISMATCH = "INTEGRITY_MISMATCH"
    EVIDENCE_GAP = "EVIDENCE_GAP"
    CURSOR_INVALID = "CURSOR_INVALID"
    DEADLINE_EXCEEDED = "DEADLINE_EXCEEDED"
    BUDGET_EXHAUSTED = "BUDGET_EXHAUSTED"
    CANCELLED = "CANCELLED"


ProducerStatus = Literal["READY", "NOT_READY", "DENIED", "UNAVAILABLE", "NOT_CALLED"]


@dataclass(frozen=True, slots=True)
class RetrievalResult:
    status: ResultStatus
    producer_status: ProducerStatus
    candidates: tuple[GraphCandidate, ...] = ()
    attempt_count: int = 0
    graph_call_count: int = 0
    next_cursor: str | None = None
    error_code: ReasonCode | None = None
    error_message: str | None = None
    warning_codes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not 0 <= self.graph_call_count <= self.attempt_count <= 3:
            raise ValueError("execution counters are incoherent")
        if self.status is ResultStatus.SUCCEEDED:
            if not self.candidates or self.error_code is not None:
                raise ValueError("success requires candidates without error")
        elif self.status is ResultStatus.NO_MATCH:
            if self.candidates or self.error_code is not None:
                raise ValueError("no-match cannot carry candidates or error")
        elif self.candidates or self.error_code is None:
            raise ValueError("failure requires one safe error and no candidates")


__all__ = ["ResultStatus", "RetrievalResult"]
