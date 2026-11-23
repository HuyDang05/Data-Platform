"""Honest branch and composed outcome rules."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .errors import BudgetExceeded, InvariantViolation


class Requirement(StrEnum):
    REQUIRED = "REQUIRED"
    OPTIONAL = "OPTIONAL"


class BranchState(StrEnum):
    SUCCEEDED = "SUCCEEDED"
    EMPTY = "EMPTY"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"
    UNSUPPORTED = "UNSUPPORTED"


@dataclass(frozen=True, slots=True)
class BranchOutcome:
    branch_id: str
    requirement: Requirement
    state: BranchState
    result_count: int = 0


@dataclass(frozen=True, slots=True)
class EvidenceRef:
    evidence_id: str


@dataclass(frozen=True, slots=True)
class ResultProjection:
    result_id: str
    payload: dict[str, Any]
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ComposedOutcome:
    status: str
    results: tuple[ResultProjection, ...]
    evidence: tuple[EvidenceRef, ...]
    masked_fields: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        evidence_ids = {item.evidence_id for item in self.evidence}
        if len(evidence_ids) != len(self.evidence):
            raise InvariantViolation("evidence identifiers must be unique")
        if any(not set(item.evidence_ids).issubset(evidence_ids) for item in self.results):
            raise InvariantViolation("result references missing evidence")
        if self.status in {"ANSWERED", "PARTIAL"} and not self.results:
            raise InvariantViolation("successful status requires results")

    def require_size(self, maximum_bytes: int) -> None:
        payload = {
            "status": self.status,
            "results": [
                {
                    "result_id": item.result_id,
                    "payload": item.payload,
                    "evidence_ids": item.evidence_ids,
                }
                for item in self.results
            ],
            "evidence": [item.evidence_id for item in self.evidence],
            "masked_fields": self.masked_fields,
            "warnings": self.warnings,
        }
        if len(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()) > maximum_bytes:
            raise BudgetExceeded("composed response exceeds its byte budget")


def aggregate_status(
    outcomes: tuple[BranchOutcome, ...],
    *,
    evidence_complete: bool,
    needs_disambiguation: bool = False,
    evidence_partial: bool = False,
) -> str:
    if needs_disambiguation:
        return "NEEDS_DISAMBIGUATION"
    if any(
        item.requirement is Requirement.REQUIRED
        and item.state not in {BranchState.SUCCEEDED, BranchState.EMPTY}
        for item in outcomes
    ):
        raise InvariantViolation("required branch failure cannot be projected as a result")
    if not evidence_complete and any(item.result_count for item in outcomes):
        return "INSUFFICIENT_EVIDENCE"
    if not any(item.result_count for item in outcomes):
        return "NO_MATCH"
    if evidence_partial:
        # Supported only by chains whose missing links are optional: a narrower answer.
        return "PARTIAL"
    if any(
        item.requirement is Requirement.OPTIONAL
        and item.state not in {BranchState.SUCCEEDED, BranchState.EMPTY}
        for item in outcomes
    ):
        return "PARTIAL"
    return "ANSWERED"


__all__ = [
    "BranchOutcome",
    "BranchState",
    "ComposedOutcome",
    "EvidenceRef",
    "Requirement",
    "ResultProjection",
    "aggregate_status",
]
