"""Canonical evidence identity rules."""

from dataclasses import asdict, dataclass

from .fingerprint import namespaced_sha256


@dataclass(frozen=True, slots=True)
class EvidenceIdentity:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    artifact_id: str
    artifact_version: int
    artifact_checksum: str
    evidence_kind: str
    public_id: str
    public_version: int
    public_checksum: str
    discriminator: tuple[tuple[str, str], ...] = ()

    @property
    def evidence_id(self) -> str:
        return namespaced_sha256("data-platform.l4.m07.evidence.v1", asdict(self))


__all__ = ["EvidenceIdentity"]
