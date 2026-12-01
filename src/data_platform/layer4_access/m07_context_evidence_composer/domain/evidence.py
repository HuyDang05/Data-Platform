"""Canonical request-local evidence values."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .identity import EvidenceIdentity


@dataclass(frozen=True, slots=True)
class CanonicalEvidence:
    identity: EvidenceIdentity
    step_id: str
    step_ordinal: int
    binding_ref: str
    classification: str
    payload: dict[str, Any] = field(default_factory=dict)

    @property
    def evidence_id(self) -> str:
        return self.identity.evidence_id


__all__ = ["CanonicalEvidence"]
