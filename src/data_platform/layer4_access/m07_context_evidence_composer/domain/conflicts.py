"""Material conflict grouping without retrieval-score precedence."""

from dataclasses import asdict, dataclass

from .fingerprint import namespaced_sha256


@dataclass(frozen=True, slots=True)
class ConflictGroup:
    binding_ref: str
    subject_id: str
    predicate: str
    reason: str
    material: bool
    assertion_ids: tuple[str, ...]
    evidence_ids: tuple[str, ...]

    @property
    def conflict_id(self) -> str:
        return namespaced_sha256("data-platform.l4.m07.conflict.v1", asdict(self))


__all__ = ["ConflictGroup"]
