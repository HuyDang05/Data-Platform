"""Unicode code-point source spans and evidence bindings."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from hashlib import sha256


class SpanRole(StrEnum):
    PRIMARY = "PRIMARY"
    OVERLAP = "OVERLAP"
    HEADER_CONTEXT = "HEADER_CONTEXT"
    DEPENDENCY_CONTEXT = "DEPENDENCY_CONTEXT"


@dataclass(frozen=True, slots=True)
class SourceSpan:
    source_ref: str
    start_cp: int
    end_cp_exclusive: int
    role: SpanRole
    evidence_ref: str
    evidence_checksum: str

    def __post_init__(self) -> None:
        if self.start_cp < 0 or self.end_cp_exclusive <= self.start_cp:
            raise ValueError("source span must be a non-empty Unicode code-point interval")
        if len(self.evidence_checksum) != 64:
            raise ValueError("evidence checksum must be sha256")

    def extract(self, text: str) -> str:
        if self.end_cp_exclusive > len(text):
            raise ValueError("span exceeds source text")
        return text[self.start_cp : self.end_cp_exclusive]

    def verify(self, text: str) -> bool:
        return sha256(self.extract(text).encode("utf-8")).hexdigest() == self.evidence_checksum


__all__ = ["SourceSpan", "SpanRole"]
