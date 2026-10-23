"""Explicit domain/row mapping with UTC normalization."""

from __future__ import annotations

from datetime import UTC, datetime

from ...domain.manifests import CandidateState, ManifestCandidate, StructureLocation
from ...domain.references import ReadReference, ReferenceState
from ...domain.runs import LeaseClaim, RunAggregate
from ...domain.values import AdapterSnapshot, ChangeType, ExecutionBudget, RunSnapshot, RunState
from .models import DiscoveryRunRow, ManifestCandidateRow, ReadReferenceRow, ValidationRunRow


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("database timestamps must be timezone-aware")
    return value.astimezone(UTC)


def run_to_row(run: RunAggregate) -> ValidationRunRow:
    return ValidationRunRow(
        run_id=run.run_id,
        organization_id=run.snapshot.organization_id,
        source_id=run.snapshot.source_id,
        config_version_id=run.snapshot.config_version_id,
        config_hash=run.snapshot.config_hash,
        adapter_snapshot={
            "key": run.snapshot.adapter.key,
            "version": run.snapshot.adapter.version,
            "checksum": run.snapshot.adapter.checksum,
            "connector_key": run.snapshot.connector_key,
        },
        policy_version=run.snapshot.policy_version,
        budget={
            "max_attempts": run.snapshot.budget.max_attempts,
            "max_pages": run.snapshot.budget.max_pages,
            "max_items": run.snapshot.budget.max_items,
            "max_bytes": run.snapshot.budget.max_bytes,
            "deadline_seconds": run.snapshot.budget.deadline_seconds,
        },
        state=run.state.value,
        attempt=run.attempt,
        lease_owner=run.lease.owner if run.lease else None,
        lease_expires_at=run.lease.expires_at if run.lease else None,
        queued_at=utc(run.snapshot.queued_at),
        completed_at=utc(run.completed_at) if run.completed_at else None,
        terminal_code=run.terminal_code,
    )


def row_to_run(row: ValidationRunRow | DiscoveryRunRow) -> RunAggregate:
    adapter = AdapterSnapshot(**row.adapter_snapshot)
    budget = ExecutionBudget(**row.budget)
    snapshot = RunSnapshot(
        row.organization_id,
        row.source_id,
        row.config_version_id,
        row.config_hash,
        adapter,
        row.policy_version,
        budget,
        utc(row.queued_at),
    )
    lease = (
        LeaseClaim(row.lease_owner, row.attempt, utc(row.queued_at), utc(row.lease_expires_at))
        if row.lease_owner and row.lease_expires_at
        else None
    )
    return RunAggregate(
        row.run_id,
        snapshot,
        RunState(row.state),
        row.attempt,
        lease,
        row.terminal_code,
        utc(row.completed_at) if row.completed_at else None,
    )


def candidate_to_row(candidate: ManifestCandidate, organization_id: str) -> ManifestCandidateRow:
    structure = {
        "byte_size": candidate.structure.byte_size,
        "checksum": candidate.structure.checksum,
        "inline": candidate.structure.inline.decode() if candidate.structure.inline else None,
        "artefact_uri": candidate.structure.artefact_uri,
    }
    return ManifestCandidateRow(
        candidate_id=candidate.candidate_id,
        organization_id=organization_id,
        source_id=candidate.source_id,
        config_version_id=candidate.config_version_id,
        discovery_run_id=candidate.discovery_run_id,
        structure=structure,
        fingerprint=candidate.fingerprint,
        change_type=candidate.change_type.value,
        provenance={
            **(candidate.provenance or {}),
            "policy_version": candidate.policy_version,
        },
        state=candidate.state.value,
        created_at=utc(candidate.created_at),
    )


def row_to_candidate(row: ManifestCandidateRow) -> ManifestCandidate:
    inline = row.structure.get("inline")
    structure = StructureLocation(
        byte_size=int(row.structure["byte_size"]),
        checksum=str(row.structure["checksum"]),
        inline=str(inline).encode() if inline is not None else None,
        artefact_uri=row.structure.get("artefact_uri"),
    )
    return ManifestCandidate(
        row.candidate_id,
        row.source_id,
        row.config_version_id,
        row.discovery_run_id,
        structure,
        row.fingerprint,
        ChangeType(row.change_type),
        utc(row.created_at),
        CandidateState(row.state),
        provenance={
            key: value for key, value in row.provenance.items() if key != "policy_version"
        },
        policy_version=str(row.provenance.get("policy_version") or ""),
    )


def row_to_reference(row: ReadReferenceRow) -> ReadReference:
    return ReadReference(
        row.reference_id,
        row.source_id,
        row.config_version_id,
        row.manifest_id,
        frozenset(row.binding["capabilities"]),
        utc(row.issued_at),
        utc(row.expires_at),
        ReferenceState(row.status),
        row.aggregate_version,
        row.terminal_reason,
    )
