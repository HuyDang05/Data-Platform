from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ReferenceValidation:
    reference_root: str
    evidence_root: str
    lineage_root: str
    required_links_complete: bool
    missing_codes: tuple[str, ...] = ()


class SourceEvidenceReader(Protocol):
    def validate(
        self,
        organization_id: str,
        manifest_id: str,
        artifact_id: str,
        reference_ids: tuple[str, ...],
    ) -> ReferenceValidation: ...


__all__ = ["ReferenceValidation", "SourceEvidenceReader"]
