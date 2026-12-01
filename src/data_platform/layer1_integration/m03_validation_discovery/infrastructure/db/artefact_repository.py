"""Manifest candidate, immutable history, and reference persistence."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...domain.manifests import ManifestCandidate, SourceManifest
from ...domain.references import ReadReference
from .mappers import candidate_to_row, row_to_candidate, row_to_reference
from .models import ManifestCandidateRow, ReadReferenceRow, SourceManifestRow


class SqlArtefactRepository:
    def __init__(self, session: Session, organization_id: str) -> None:
        self._session = session
        self._organization_id = organization_id

    def candidate(self, candidate_id: UUID) -> ManifestCandidate | None:
        row = self._session.get(ManifestCandidateRow, candidate_id)
        return row_to_candidate(row) if row else None

    def save_candidate(self, candidate: ManifestCandidate) -> None:
        self._session.merge(candidate_to_row(candidate, self._organization_id))

    def latest_candidate(self, source_id: UUID) -> ManifestCandidate | None:
        row = self._session.scalar(
            select(ManifestCandidateRow)
            .where(
                ManifestCandidateRow.organization_id == self._organization_id,
                ManifestCandidateRow.source_id == source_id,
            )
            .order_by(ManifestCandidateRow.created_at.desc())
            .limit(1)
        )
        return row_to_candidate(row) if row is not None else None

    def current(self, source_id: UUID) -> SourceManifest | None:
        row = self._session.scalar(
            select(SourceManifestRow)
            .where(SourceManifestRow.source_id == source_id, SourceManifestRow.status == "CURRENT")
            .with_for_update()
        )
        if row is None:
            return None
        return SourceManifest(
            row.manifest_id,
            row.source_id,
            row.manifest_version,
            row.candidate_id,
            row.fingerprint,
            row.published_at,
            row.status == "CURRENT",
            row.superseded_at,
        )

    def next_version(self, source_id: UUID) -> int:
        value = self._session.scalar(
            select(func.coalesce(func.max(SourceManifestRow.manifest_version), 0)).where(
                SourceManifestRow.source_id == source_id
            )
        )
        return int(value or 0) + 1

    def save_manifest(self, manifest: SourceManifest) -> None:
        if manifest.published_at is None:
            raise ValueError("published manifest requires published_at")
        candidate = self._session.get(ManifestCandidateRow, manifest.candidate_id)
        if candidate is None:
            raise ValueError("published manifest requires its durable candidate")
        self._session.merge(
            SourceManifestRow(
                manifest_id=manifest.manifest_id,
                organization_id=self._organization_id,
                source_id=manifest.source_id,
                config_version_id=candidate.config_version_id,
                candidate_id=manifest.candidate_id,
                manifest_version=manifest.version,
                content={"canonical_structure": candidate.structure},
                fingerprint=manifest.fingerprint,
                status="CURRENT" if manifest.current else "SUPERSEDED",
                published_at=manifest.published_at,
                superseded_at=manifest.superseded_at,
            )
        )

    def get(self, reference_id: UUID) -> ReadReference | None:
        row = self._session.get(ReadReferenceRow, reference_id)
        return row_to_reference(row) if row else None

    def active(self, source_id: UUID) -> ReadReference | None:
        row = self._session.scalar(
            select(ReadReferenceRow)
            .where(ReadReferenceRow.source_id == source_id, ReadReferenceRow.status == "ACTIVE")
            .with_for_update()
        )
        return row_to_reference(row) if row else None

    def save(self, reference: ReadReference) -> None:
        self._session.merge(
            ReadReferenceRow(
                reference_id=reference.reference_id,
                organization_id=self._organization_id,
                source_id=reference.source_id,
                config_version_id=reference.config_version_id,
                manifest_id=reference.manifest_id,
                binding={"capabilities": sorted(reference.capabilities)},
                status=reference.state.value,
                aggregate_version=reference.aggregate_version,
                issued_at=reference.issued_at,
                expires_at=reference.expires_at,
                terminal_reason=reference.terminal_reason,
            )
        )
