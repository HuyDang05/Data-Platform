"""Immutable desired manifest and lifecycle."""

from dataclasses import dataclass, replace
from enum import StrEnum

from .artifacts import ArtifactGroup, Omission
from .canonicalization import canonical_hash


class ManifestLifecycle(StrEnum):
    DRAFT = "DRAFT"
    COMMITTING = "COMMITTING"
    FAILED_COMMIT = "FAILED_COMMIT"
    PUBLISHED = "PUBLISHED"
    SUPERSEDED = "SUPERSEDED"
    REVOKED = "REVOKED"


@dataclass(frozen=True, slots=True)
class ArtifactManifest:
    manifest_id: str
    logical_id: str
    version: int
    organization_id: str
    root_run_id: str
    generation: int
    scope_key: str
    groups: tuple[ArtifactGroup, ...]
    omissions: tuple[Omission, ...]
    quality_report_id: str
    lineage_root: str
    completeness: str
    workflow_snapshot_id: str = "unbound"
    input_root: str = "0" * 64
    policy_root: str = "0" * 64
    lifecycle: ManifestLifecycle = ManifestLifecycle.DRAFT

    @property
    def content_checksum(self) -> str:
        material = {
            "logical_id": self.logical_id,
            "version": self.version,
            "org": self.organization_id,
            "run": self.root_run_id,
            "generation": self.generation,
            "scope": self.scope_key,
            "groups": [
                (
                    g.kind,
                    g.required,
                    g.applicable,
                    g.applicability_proof,
                    [
                        (e.logical_id, e.version, e.checksum, e.size_bytes)
                        for e in sorted(g.entries, key=lambda x: (x.logical_id, x.version))
                    ],
                )
                for g in sorted(self.groups, key=lambda x: x.kind)
            ],
            "omissions": [
                (o.group_kind, o.target_id, o.reason_code, o.omitted_count, o.omitted_root)
                for o in sorted(self.omissions, key=lambda x: (x.group_kind, x.target_id))
            ],
            "quality": self.quality_report_id,
            "lineage": self.lineage_root,
            "workflow_snapshot": self.workflow_snapshot_id,
            "input_root": self.input_root,
            "policy_root": self.policy_root,
            "completeness": self.completeness,
        }
        return canonical_hash("L2-M08-MANIFEST-V1", material)

    def transition(self, next_state: ManifestLifecycle) -> "ArtifactManifest":
        allowed = {
            ManifestLifecycle.DRAFT: {ManifestLifecycle.COMMITTING},
            ManifestLifecycle.COMMITTING: {
                ManifestLifecycle.PUBLISHED,
                ManifestLifecycle.FAILED_COMMIT,
            },
            ManifestLifecycle.PUBLISHED: {ManifestLifecycle.SUPERSEDED, ManifestLifecycle.REVOKED},
        }
        if next_state not in allowed.get(self.lifecycle, set()):
            raise ValueError("forbidden manifest transition")
        return replace(self, lifecycle=next_state)


__all__ = ["ArtifactManifest", "ManifestLifecycle"]
