"""Reference receipt: issued when planning ends, BEFORE any store writes.

It is distinct from the completion ``MaterializationReceipt`` (issued only after every store
verified). Stores present it on every page so M04 can prove each reference belongs to the job.
"""

from dataclasses import dataclass
from typing import Literal

from .manifests import _sha, canonical_hash


@dataclass(frozen=True, slots=True)
class ReferenceReceipt:
    receipt_id: str
    job_id: str
    organization_id: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    reference_root: str
    reference_count: int
    evidence_root: str
    declared_lineage_root: str
    required_links_complete: bool
    receipt_checksum: str
    state: Literal["ISSUED", "REVOKED"] = "ISSUED"

    def __post_init__(self) -> None:
        for value in (
            self.manifest_checksum,
            self.reference_root,
            self.evidence_root,
            self.declared_lineage_root,
            self.receipt_checksum,
        ):
            _sha(value)
        if self.reference_count < 0:
            raise ValueError("INVALID_REFERENCE_COUNT")

    @classmethod
    def issue(
        cls,
        *,
        job_id: str,
        organization_id: str,
        manifest_id: str,
        manifest_version: int,
        manifest_checksum: str,
        reference_root: str,
        reference_count: int,
        evidence_root: str,
        manifest_lineage_root: str,
        entry_root: str,
        required_links_complete: bool,
    ) -> "ReferenceReceipt":
        receipt_id = canonical_hash("L3-M04-REFERENCE-RECEIPT-ID-V1", (job_id,))
        declared_root = canonical_hash(
            "L3-M04-DECLARED-LINEAGE-V1", (manifest_lineage_root, entry_root)
        )
        checksum = canonical_hash(
            "L3-M04-REFERENCE-RECEIPT-V1",
            (
                receipt_id,
                job_id,
                organization_id,
                manifest_id,
                manifest_version,
                manifest_checksum,
                reference_root,
                reference_count,
                evidence_root,
                declared_root,
                required_links_complete,
            ),
        )
        return cls(
            receipt_id,
            job_id,
            organization_id,
            manifest_id,
            manifest_version,
            manifest_checksum,
            reference_root,
            reference_count,
            evidence_root,
            declared_root,
            required_links_complete,
            checksum,
        )


__all__ = ["ReferenceReceipt"]
