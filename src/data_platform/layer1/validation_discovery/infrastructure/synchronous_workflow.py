"""Synchronous PostgreSQL workflow backed by the M03-owned SQL tables."""

from __future__ import annotations

import base64
import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1.connector_adapters.contracts.v1 import (
    AdapterPinV1 as M02AdapterPinV1,
)
from data_platform.layer1.connector_adapters.contracts.v1 import (
    ConnectorOperationV1,
    PostgreSQLEndpointV1,
)

from ..application.ports.connectors import ConnectorPort
from ..application.ports.source_registry import (
    OperationalSourceRegistryPort,
    SourcePublicationParticipant,
)
from ..contracts.v1 import AdapterPinV1, M03PublicationFactV1, OperationalSourceConfigV1
from ..domain.canonicalization import canonical_json, canonical_structure, fingerprint
from ..domain.classification import classify
from ..domain.validation import VALIDATION_ORDER
from .db.models import (
    CommandReceiptRow,
    DiscoveryCheckpointRow,
    DiscoveryPageReceiptRow,
    DiscoveryRunRow,
    ManifestCandidateRow,
    ObservedHealthRow,
    ReadReferenceRow,
    SourceManifestRow,
    ValidationRunRow,
    ValidationStepResultRow,
)

POLICY_VERSION = "postgresql-operational-v1"
REFERENCE_CAPABILITIES = ("DISCOVER_STRUCTURE", "READ_METADATA")


class M03WorkflowError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class SynchronousPostgreSQLWorkflow:
    """Execute bounded validation/discovery inline while PostgreSQL remains authoritative."""

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session],
        sources: OperationalSourceRegistryPort,
        publisher: SourcePublicationParticipant,
        connector: ConnectorPort,
    ) -> None:
        self._sessions = session_factory
        self._sources = sources
        self._publisher = publisher
        self._connector = connector

    def request_validation(
        self, source_id: UUID, config_version_id: UUID, idempotency_key: str
    ) -> UUID:
        config = self._config(source_id, config_version_id)
        replay = self._receipt(config.organization_id, "REQUEST_VALIDATION", idempotency_key)
        if replay is not None:
            return UUID(str(replay["run_id"]))
        now, run_id, request_id = _now(), uuid4(), uuid4()
        snapshot = _snapshot(config, request_id)
        with self._sessions.begin() as session:
            session.add(
                ValidationRunRow(
                    run_id=run_id,
                    organization_id=config.organization_id,
                    source_id=source_id,
                    config_version_id=config_version_id,
                    config_hash=config.config_hash,
                    adapter_snapshot=snapshot,
                    policy_version=POLICY_VERSION,
                    budget=_budget(),
                    state="RUNNING",
                    attempt=1,
                    lease_owner="in-process",
                    lease_expires_at=now + timedelta(minutes=15),
                    queued_at=now,
                    completed_at=None,
                    terminal_code=None,
                )
            )
        operation = _operation(config, run_id, "VALIDATE_CONNECTION")
        result = self._connector.validate(operation)
        completed = _now()
        succeeded = result.outcome.value == "SUCCEEDED"
        failure_code = result.error.code if result.error else None
        failed_order = _failed_step_order(result.error.category.value if result.error else None)
        health = _health(result.error.category.value if result.error else None)
        with self._sessions.begin() as session:
            row = session.get(ValidationRunRow, run_id, with_for_update=True)
            if row is None:  # pragma: no cover - guarded by the preceding insert
                raise RuntimeError("validation run disappeared")
            row.state = "SUCCEEDED" if succeeded else "FAILED"
            row.completed_at = completed
            row.terminal_code = failure_code
            row.lease_owner = None
            row.lease_expires_at = None
            for order, step in enumerate(VALIDATION_ORDER, start=1):
                step_status = (
                    "PASSED"
                    if succeeded or order < failed_order
                    else "FAILED"
                    if order == failed_order
                    else "SKIPPED"
                )
                evidence = {
                    "operation": "VALIDATE_CONNECTION",
                    "normalized": True,
                    "fact_names": [fact.name for fact in result.facts],
                }
                encoded = canonical_json(evidence)
                session.add(
                    ValidationStepResultRow(
                        step_result_id=uuid4(),
                        run_id=run_id,
                        attempt=1,
                        step_order=order,
                        step_name=step.value,
                        status=step_status,
                        evidence=evidence,
                        evidence_size=len(encoded),
                        truncated=False,
                        error_code=failure_code if step_status == "FAILED" else None,
                        native_error_fingerprint=(
                            result.error.cause_fingerprint
                            if result.error and step_status == "FAILED"
                            else None
                        ),
                    )
                )
            existing_health = session.scalar(
                select(ObservedHealthRow).where(
                    ObservedHealthRow.source_id == source_id,
                    ObservedHealthRow.upstream_revision == config.upstream_revision,
                )
            )
            detail: dict[str, Any] = {"reason_code": failure_code, "warning_codes": []}
            if existing_health is None:
                session.add(
                    ObservedHealthRow(
                        observation_id=uuid4(),
                        organization_id=config.organization_id,
                        source_id=source_id,
                        config_version_id=config_version_id,
                        validation_run_id=run_id,
                        status=health,
                        upstream_revision=config.upstream_revision,
                        observed_at=completed,
                        safe_detail=detail,
                    )
                )
            else:
                existing_health.config_version_id = config_version_id
                existing_health.validation_run_id = run_id
                existing_health.status = health
                existing_health.observed_at = completed
                existing_health.safe_detail = detail
            self._add_receipt(
                session,
                config.organization_id,
                "REQUEST_VALIDATION",
                idempotency_key,
                {"run_id": str(run_id)},
                now,
            )
        self._connector.close(str(run_id))
        return run_id

    def get_validation(self, run_id: UUID) -> dict[str, Any]:
        with self._sessions() as session:
            row = session.get(ValidationRunRow, run_id)
            if row is None:
                raise M03WorkflowError(404, "validation run was not found")
            steps = list(
                session.scalars(
                    select(ValidationStepResultRow)
                    .where(ValidationStepResultRow.run_id == run_id)
                    .order_by(ValidationStepResultRow.step_order)
                )
            )
            snapshot = row.adapter_snapshot
            health = session.scalar(
                select(ObservedHealthRow)
                .where(ObservedHealthRow.validation_run_id == run_id)
                .order_by(ObservedHealthRow.observed_at.desc())
            )
            return {
                "schema_version": "1.0",
                "validation_run_id": str(row.run_id),
                "organization_id": row.organization_id,
                "source_id": str(row.source_id),
                "config_version_id": str(row.config_version_id),
                "config_hash": row.config_hash,
                "adapter_pin": _public_pin(snapshot),
                "policy_version": row.policy_version,
                "status": row.state,
                "steps": [
                    _step_projection(item, row.queued_at, row.completed_at) for item in steps
                ],
                "observed_health": health.status if health else "UNKNOWN",
                "error_code": row.terminal_code,
                "requested_at": row.queued_at.isoformat(),
                "completed_at": row.completed_at.isoformat() if row.completed_at else None,
                "request_id": snapshot["request_id"],
                "correlation_id": snapshot["correlation_id"],
            }

    def cancel_validation(self, run_id: UUID, idempotency_key: str) -> dict[str, Any]:
        del idempotency_key
        with self._sessions.begin() as session:
            row = session.get(ValidationRunRow, run_id, with_for_update=True)
            if row is None:
                raise M03WorkflowError(404, "validation run was not found")
            if row.state in {"QUEUED", "RUNNING"}:
                row.state, row.completed_at = "CANCELLED", _now()
            return {"resource_id": str(run_id), "status": row.state}

    def request_discovery(
        self, source_id: UUID, config_version_id: UUID, idempotency_key: str
    ) -> UUID:
        config = self._config(source_id, config_version_id)
        replay = self._receipt(config.organization_id, "REQUEST_DISCOVERY", idempotency_key)
        if replay is not None:
            return UUID(str(replay["run_id"]))
        with self._sessions() as session:
            validation = session.scalar(
                select(ValidationRunRow)
                .where(
                    ValidationRunRow.source_id == source_id,
                    ValidationRunRow.config_version_id == config_version_id,
                    ValidationRunRow.state == "SUCCEEDED",
                )
                .order_by(ValidationRunRow.completed_at.desc())
            )
        if validation is None:
            raise M03WorkflowError(409, "successful validation is required before discovery")
        now, run_id, request_id = _now(), uuid4(), uuid4()
        snapshot = _snapshot(config, request_id)
        with self._sessions.begin() as session:
            session.add(
                DiscoveryRunRow(
                    run_id=run_id,
                    organization_id=config.organization_id,
                    source_id=source_id,
                    config_version_id=config_version_id,
                    validation_run_id=validation.run_id,
                    config_hash=config.config_hash,
                    adapter_snapshot=snapshot,
                    policy_version=POLICY_VERSION,
                    budget=_budget(),
                    state="RUNNING",
                    attempt=1,
                    lease_owner="in-process",
                    lease_expires_at=now + timedelta(minutes=15),
                    queued_at=now,
                    completed_at=None,
                    terminal_code=None,
                )
            )
        items: list[dict[str, Any]] = []
        cursor = None
        sequence = 1
        accepted_bytes = 0
        completed_scopes: set[str] = set()
        warning_codes: set[str] = set()
        try:
            while True:
                operation = _operation(
                    config,
                    run_id,
                    "DISCOVER_STRUCTURE",
                    cursor=cursor,
                    sequence=sequence,
                )
                page = self._connector.discover(operation)
                page_items = [item.model_dump(mode="json", by_alias=True) for item in page.items]
                items.extend(page_items)
                accepted_bytes += page.page_byte_size
                completed_scopes.update(page.coverage_delta.completed_scopes)
                warning_codes.update(page.coverage_delta.warning_codes)
                with self._sessions.begin() as session:
                    session.add(
                        DiscoveryPageReceiptRow(
                            receipt_id=uuid4(),
                            run_id=run_id,
                            page_id=page.page_id,
                            sequence=page.page_sequence,
                            fingerprint=page.page_fingerprint,
                            item_count=len(page.items),
                            byte_size=page.page_byte_size,
                            coverage_delta=page.coverage_delta.model_dump(mode="json"),
                            accepted_at=_now(),
                        )
                    )
                if page.is_last_page:
                    cursor = None
                    break
                cursor = page.next_cursor
                sequence += 1
        except Exception as error:
            with self._sessions.begin() as session:
                row = session.get(DiscoveryRunRow, run_id, with_for_update=True)
                if row is not None:
                    row.state, row.completed_at = "FAILED", _now()
                    normalized = getattr(error, "error", None)
                    row.terminal_code = getattr(normalized, "code", "L1-DISCOVERY-FAILED")
                    row.lease_owner = row.lease_expires_at = None
            raise M03WorkflowError(422, "PostgreSQL metadata discovery failed") from error
        ordered = canonical_structure(items)
        structure_fingerprint = fingerprint(ordered)
        encoded = canonical_json(ordered)
        with self._sessions.begin() as session:
            current = session.scalar(
                select(SourceManifestRow).where(
                    SourceManifestRow.source_id == source_id,
                    SourceManifestRow.status == "CURRENT",
                )
            )
            previous = _manifest_items(current.content) if current else None
            config_changed = bool(current and current.config_version_id != config_version_id)
            diff = classify(previous, ordered, config_changed=config_changed)
            candidate_id = uuid4()
            completed = _now()
            session.add(
                DiscoveryCheckpointRow(
                    run_id=run_id,
                    sequence=sequence,
                    cursor=None,
                    cursor_checksum=None,
                    coverage={
                        "completed_scopes": sorted(completed_scopes),
                        "unresolved_scopes": [],
                        "warning_codes": sorted(warning_codes),
                    },
                    accepted_pages=sequence,
                    accepted_items=len(ordered),
                    accepted_bytes=accepted_bytes,
                    updated_at=completed,
                )
            )
            session.add(
                ManifestCandidateRow(
                    candidate_id=candidate_id,
                    organization_id=config.organization_id,
                    source_id=source_id,
                    config_version_id=config_version_id,
                    discovery_run_id=run_id,
                    structure={
                        "storage": "INLINE",
                        "byte_size": len(encoded),
                        "checksum": structure_fingerprint,
                        "items": ordered,
                    },
                    fingerprint=structure_fingerprint,
                    change_type=diff.change_type.value,
                    provenance={
                        "validation_run_id": str(validation.run_id),
                        "config_hash": config.config_hash,
                        "adapter_checksum": config.adapter_pin["checksum"],
                        "request_id": str(request_id),
                        "correlation_id": str(request_id),
                    },
                    state="READY",
                    created_at=completed,
                )
            )
            row = session.get(DiscoveryRunRow, run_id, with_for_update=True)
            if row is None:  # pragma: no cover
                raise RuntimeError("discovery run disappeared")
            row.state, row.completed_at = "SUCCEEDED", completed
            row.lease_owner = row.lease_expires_at = None
            self._add_receipt(
                session,
                config.organization_id,
                "REQUEST_DISCOVERY",
                idempotency_key,
                {"run_id": str(run_id)},
                now,
            )
        self._connector.close(str(run_id))
        return run_id

    def get_discovery(self, run_id: UUID) -> dict[str, Any]:
        with self._sessions() as session:
            row = session.get(DiscoveryRunRow, run_id)
            if row is None:
                raise M03WorkflowError(404, "discovery run was not found")
            checkpoint = session.get(DiscoveryCheckpointRow, run_id)
            candidate = session.scalar(
                select(ManifestCandidateRow).where(ManifestCandidateRow.discovery_run_id == run_id)
            )
            coverage = checkpoint.coverage if checkpoint else {}
            return {
                "schema_version": "1.0",
                "discovery_run_id": str(row.run_id),
                "organization_id": row.organization_id,
                "source_id": str(row.source_id),
                "config_version_id": str(row.config_version_id),
                "validation_run_id": str(row.validation_run_id),
                "config_hash": row.config_hash,
                "adapter_pin": _public_pin(row.adapter_snapshot),
                "policy_version": row.policy_version,
                "status": row.state,
                "attempt": row.attempt,
                "coverage": {
                    "completed_scopes": coverage.get("completed_scopes", []),
                    "unresolved_scopes": coverage.get("unresolved_scopes", []),
                    "accepted_pages": checkpoint.accepted_pages if checkpoint else 0,
                    "accepted_items": checkpoint.accepted_items if checkpoint else 0,
                    "warning_codes": coverage.get("warning_codes", []),
                    "partial_reason": None,
                },
                "candidate_id": str(candidate.candidate_id) if candidate else None,
                "change_type": candidate.change_type if candidate else None,
                "fingerprint": candidate.fingerprint if candidate else None,
                "error_code": row.terminal_code,
                "requested_at": row.queued_at.isoformat(),
                "completed_at": row.completed_at.isoformat() if row.completed_at else None,
                "request_id": row.adapter_snapshot["request_id"],
                "correlation_id": row.adapter_snapshot["correlation_id"],
            }

    def cancel_discovery(self, run_id: UUID, idempotency_key: str) -> dict[str, Any]:
        del idempotency_key
        with self._sessions.begin() as session:
            row = session.get(DiscoveryRunRow, run_id, with_for_update=True)
            if row is None:
                raise M03WorkflowError(404, "discovery run was not found")
            if row.state in {"QUEUED", "RUNNING"}:
                row.state, row.completed_at = "CANCELLED", _now()
            return {"resource_id": str(run_id), "status": row.state}

    def resume_discovery(self, run_id: UUID, idempotency_key: str) -> UUID:
        del idempotency_key
        with self._sessions() as session:
            row = session.get(DiscoveryRunRow, run_id)
            if row is None:
                raise M03WorkflowError(404, "discovery run was not found")
        raise M03WorkflowError(409, "in-process discovery does not create resumable partial runs")

    def publish_candidate(
        self,
        candidate_id: UUID,
        config_version_id: UUID,
        acknowledge_breaking_change: bool,
        idempotency_key: str,
    ) -> dict[str, Any]:
        with self._sessions() as session:
            candidate = session.get(ManifestCandidateRow, candidate_id)
            if candidate is None:
                raise M03WorkflowError(404, "manifest candidate was not found")
            if candidate.config_version_id != config_version_id:
                raise M03WorkflowError(409, "candidate configuration mismatch")
            replay = session.scalar(
                select(CommandReceiptRow).where(
                    CommandReceiptRow.organization_id == candidate.organization_id,
                    CommandReceiptRow.command_kind == "PUBLISH_CANDIDATE",
                    CommandReceiptRow.key == idempotency_key,
                )
            )
            if replay is not None:
                return {**replay.result, "replayed": True}
            discovery = session.get(DiscoveryRunRow, candidate.discovery_run_id)
            if discovery is None or discovery.state != "SUCCEEDED":
                raise M03WorkflowError(409, "successful discovery is required")
            validation = session.get(ValidationRunRow, discovery.validation_run_id)
            if validation is None or validation.state != "SUCCEEDED":
                raise M03WorkflowError(409, "successful validation is required")
            config = self._config(candidate.source_id, candidate.config_version_id)
        if candidate.change_type == "BREAKING" and not acknowledge_breaking_change:
            raise M03WorkflowError(409, "breaking change acknowledgement is required")
        if candidate.change_type == "NO_CHANGE":
            result = {
                "candidate_id": str(candidate_id),
                "manifest_id": None,
                "reference_id": None,
                "change_type": "NO_CHANGE",
                "replayed": False,
            }
            with self._sessions.begin() as session:
                current = session.get(ManifestCandidateRow, candidate_id, with_for_update=True)
                if current is not None:
                    current.state = "PUBLISHED"
                self._add_receipt(
                    session,
                    candidate.organization_id,
                    "PUBLISH_CANDIDATE",
                    idempotency_key,
                    result,
                    _now(),
                )
            return result
        now = _now()
        fact = M03PublicationFactV1(
            organization_id=candidate.organization_id,
            source_id=candidate.source_id,
            config_version_id=candidate.config_version_id,
            validation_run_id=validation.run_id,
            discovery_run_id=discovery.run_id,
            candidate_id=candidate.candidate_id,
            candidate_observed_at=candidate.created_at,
            config_hash=config.config_hash,
            structure_fingerprint=candidate.fingerprint,
            change_type=cast(Any, candidate.change_type),
            adapter_pin=AdapterPinV1.model_validate(config.adapter_pin),
            adapter_status="ENABLED",
            validation_policy_version=POLICY_VERSION,
            discovery_policy_version=POLICY_VERSION,
            breaking_acknowledgement_required=candidate.change_type == "BREAKING",
            breaking_acknowledged=acknowledge_breaking_change,
        )
        manifest_id, reference_id = uuid4(), uuid4()
        with self._sessions.begin() as session:
            locked = session.get(ManifestCandidateRow, candidate_id, with_for_update=True)
            if locked is None or locked.state not in {"READY", "PUBLISHED"}:
                raise M03WorkflowError(409, "candidate is not publishable")
            self._publisher.prepare(fact, session)
            previous = session.scalar(
                select(SourceManifestRow)
                .where(
                    SourceManifestRow.source_id == candidate.source_id,
                    SourceManifestRow.status == "CURRENT",
                )
                .with_for_update()
            )
            previous_reference = session.scalar(
                select(ReadReferenceRow)
                .where(
                    ReadReferenceRow.source_id == candidate.source_id,
                    ReadReferenceRow.status == "ACTIVE",
                )
                .with_for_update()
            )
            version = (
                int(
                    session.scalar(
                        select(
                            func.coalesce(func.max(SourceManifestRow.manifest_version), 0)
                        ).where(SourceManifestRow.source_id == candidate.source_id)
                    )
                    or 0
                )
                + 1
            )
            if previous is not None:
                previous.status, previous.superseded_at = "SUPERSEDED", now
                previous.content = {
                    **previous.content,
                    "status": "SUPERSEDED",
                    "superseded_at": now.isoformat(),
                }
            if previous_reference is not None:
                previous_reference.status = "REVOKED"
                previous_reference.terminal_reason = "REPLACED"
                previous_reference.aggregate_version += 1
                previous_reference.binding = {
                    **previous_reference.binding,
                    "status": "REVOKED",
                    "revoked_at": now.isoformat(),
                    "revoke_reason": "REPLACED",
                }
            content = _manifest_content(
                config, candidate, manifest_id, version, validation.run_id, now
            )
            session.add(
                SourceManifestRow(
                    manifest_id=manifest_id,
                    organization_id=candidate.organization_id,
                    source_id=candidate.source_id,
                    config_version_id=candidate.config_version_id,
                    candidate_id=candidate.candidate_id,
                    manifest_version=version,
                    content=content,
                    fingerprint=candidate.fingerprint,
                    status="CURRENT",
                    published_at=now,
                    superseded_at=None,
                )
            )
            binding = _reference_binding(config, manifest_id, version, reference_id, now)
            session.add(
                ReadReferenceRow(
                    reference_id=reference_id,
                    organization_id=candidate.organization_id,
                    source_id=candidate.source_id,
                    config_version_id=candidate.config_version_id,
                    manifest_id=manifest_id,
                    binding=binding,
                    status="ACTIVE",
                    aggregate_version=1,
                    issued_at=now,
                    expires_at=now + timedelta(hours=24),
                    terminal_reason=None,
                )
            )
            locked.state = "PUBLISHED"
            result = {
                "candidate_id": str(candidate_id),
                "manifest_id": str(manifest_id),
                "reference_id": str(reference_id),
                "change_type": candidate.change_type,
                "replayed": False,
            }
            self._add_receipt(
                session,
                candidate.organization_id,
                "PUBLISH_CANDIDATE",
                idempotency_key,
                result,
                now,
            )
        return result

    def current_manifest(self, source_id: UUID) -> dict[str, Any]:
        with self._sessions() as session:
            row = session.scalar(
                select(SourceManifestRow).where(
                    SourceManifestRow.source_id == source_id,
                    SourceManifestRow.status == "CURRENT",
                )
            )
            if row is None:
                raise M03WorkflowError(404, "current manifest was not found")
            return dict(row.content)

    def manifest_history(
        self, source_id: UUID, cursor: str | None, page_size: int
    ) -> dict[str, Any]:
        before = _decode_cursor(cursor) if cursor else None
        with self._sessions() as session:
            statement = select(SourceManifestRow).where(SourceManifestRow.source_id == source_id)
            if before is not None:
                statement = statement.where(SourceManifestRow.manifest_version < before)
            rows = list(
                session.scalars(
                    statement.order_by(SourceManifestRow.manifest_version.desc()).limit(
                        page_size + 1
                    )
                )
            )
            has_more = len(rows) > page_size
            visible = rows[:page_size]
            return {
                "items": [dict(row.content) for row in visible],
                "next_cursor": _encode_cursor(visible[-1].manifest_version) if has_more else None,
            }

    def observed_health(self, source_id: UUID) -> dict[str, Any]:
        with self._sessions() as session:
            row = session.scalar(
                select(ObservedHealthRow)
                .where(ObservedHealthRow.source_id == source_id)
                .order_by(ObservedHealthRow.observed_at.desc())
            )
            if row is None:
                raise M03WorkflowError(404, "observed health was not found")
            return {
                "schema_version": "1.0",
                "organization_id": row.organization_id,
                "source_id": str(row.source_id),
                "config_version_id": str(row.config_version_id),
                "validation_run_id": str(row.validation_run_id),
                "status": row.status,
                "upstream_revision": row.upstream_revision,
                "observed_at": row.observed_at.isoformat(),
                "reason_code": row.safe_detail.get("reason_code"),
                "warning_codes": row.safe_detail.get("warning_codes", []),
            }

    def latest_source_status(self, source_id: UUID) -> dict[str, Any]:
        """Small management-console projection derived only from durable M03 rows."""
        with self._sessions() as session:
            validation = session.scalar(
                select(ValidationRunRow)
                .where(ValidationRunRow.source_id == source_id)
                .order_by(ValidationRunRow.queued_at.desc())
            )
            discovery = session.scalar(
                select(DiscoveryRunRow)
                .where(DiscoveryRunRow.source_id == source_id)
                .order_by(DiscoveryRunRow.queued_at.desc())
            )
            candidate = session.scalar(
                select(ManifestCandidateRow)
                .where(ManifestCandidateRow.source_id == source_id)
                .order_by(ManifestCandidateRow.created_at.desc())
            )
            current = session.scalar(
                select(SourceManifestRow).where(
                    SourceManifestRow.source_id == source_id,
                    SourceManifestRow.status == "CURRENT",
                )
            )
            return {
                "validation_status": validation.state if validation else "PENDING",
                "discovery_status": discovery.state if discovery else "PENDING",
                "classification": candidate.change_type if candidate else "INITIAL",
                "candidate_id": str(candidate.candidate_id) if candidate else None,
                "published_config_version": (
                    current.content.get("config_version_no") if current else None
                ),
                "can_publish": bool(
                    validation
                    and validation.state == "SUCCEEDED"
                    and discovery
                    and discovery.state == "SUCCEEDED"
                    and candidate
                    and candidate.state == "READY"
                ),
            }

    def candidate_structure(self, candidate_id: UUID) -> list[dict[str, Any]]:
        with self._sessions() as session:
            candidate = session.get(ManifestCandidateRow, candidate_id)
            if candidate is None:
                raise M03WorkflowError(404, "manifest candidate was not found")
            return list(cast(list[dict[str, Any]], candidate.structure.get("items", [])))

    def reference_status(self, reference_id: UUID) -> dict[str, Any]:
        with self._sessions.begin() as session:
            row = session.get(ReadReferenceRow, reference_id, with_for_update=True)
            if row is None:
                raise M03WorkflowError(404, "connector read reference was not found")
            if row.status == "ACTIVE" and _now() >= row.expires_at:
                row.status, row.terminal_reason = "EXPIRED", "TTL_EXPIRED"
                row.aggregate_version += 1
            return _reference_projection(row)

    def resolve_reference(
        self, reference_id: UUID, capabilities: tuple[str, ...], audience: str
    ) -> dict[str, Any]:
        if audience != "layer2-ingestion":
            raise M03WorkflowError(404, "connector read reference was not found")
        projection = self.reference_status(reference_id)
        if projection["status"] != "ACTIVE":
            raise M03WorkflowError(410, "connector read reference is terminal")
        allowed = set(cast(list[str], projection["capabilities"]))
        if not set(capabilities) <= allowed:
            raise M03WorkflowError(409, "requested capability is not allowed")
        return projection

    def renew_reference(self, reference_id: UUID, idempotency_key: str) -> dict[str, Any]:
        del idempotency_key
        now, new_id = _now(), uuid4()
        with self._sessions.begin() as session:
            row = session.get(ReadReferenceRow, reference_id, with_for_update=True)
            if row is None:
                raise M03WorkflowError(404, "connector read reference was not found")
            if row.status != "ACTIVE" or now >= row.expires_at:
                raise M03WorkflowError(410, "connector read reference is terminal")
            row.status, row.terminal_reason = "REVOKED", "RENEWED"
            row.aggregate_version += 1
            binding = dict(row.binding)
            binding["reference_id"] = str(new_id)
            binding["issued_at"] = now.isoformat()
            binding["expires_at"] = (now + timedelta(hours=24)).isoformat()
            session.add(
                ReadReferenceRow(
                    reference_id=new_id,
                    organization_id=row.organization_id,
                    source_id=row.source_id,
                    config_version_id=row.config_version_id,
                    manifest_id=row.manifest_id,
                    binding=binding,
                    status="ACTIVE",
                    aggregate_version=1,
                    issued_at=now,
                    expires_at=now + timedelta(hours=24),
                    terminal_reason=None,
                )
            )
        return {"resource_id": str(new_id), "status": "ACTIVE"}

    def _config(self, source_id: UUID, config_version_id: UUID) -> OperationalSourceConfigV1:
        try:
            return self._sources.operational_config(source_id, config_version_id)
        except LookupError as error:
            raise M03WorkflowError(404, "source configuration was not found") from error

    def _receipt(self, organization_id: str, kind: str, key: str) -> dict[str, Any] | None:
        with self._sessions() as session:
            row = session.scalar(
                select(CommandReceiptRow).where(
                    CommandReceiptRow.organization_id == organization_id,
                    CommandReceiptRow.command_kind == kind,
                    CommandReceiptRow.key == key,
                )
            )
            return dict(row.result) if row else None

    @staticmethod
    def _add_receipt(
        session: Session,
        organization_id: str,
        kind: str,
        key: str,
        result: dict[str, Any],
        now: datetime,
    ) -> None:
        session.add(
            CommandReceiptRow(
                receipt_id=uuid4(),
                organization_id=organization_id,
                command_kind=kind,
                key=key,
                request_hash=hashlib.sha256(f"{kind}:{key}".encode()).hexdigest(),
                result=result,
                created_at=now,
                expires_at=now + timedelta(hours=24),
            )
        )


def _now() -> datetime:
    return datetime.now(UTC)


def _budget() -> dict[str, int]:
    return {
        "max_attempts": 1,
        "max_pages": 10_000,
        "max_items": 1_000_000,
        "max_bytes": 1_073_741_824,
        "deadline_seconds": 900,
    }


def _snapshot(config: OperationalSourceConfigV1, request_id: UUID) -> dict[str, Any]:
    return {
        **config.adapter_pin,
        "request_id": str(request_id),
        "correlation_id": str(request_id),
    }


def _public_pin(snapshot: dict[str, Any]) -> dict[str, str]:
    return {key: str(snapshot[key]) for key in ("key", "version", "checksum")}


def _operation(
    config: OperationalSourceConfigV1,
    operation_id: UUID,
    operation: str,
    *,
    cursor: Any = None,
    sequence: int = 1,
) -> ConnectorOperationV1:
    endpoint = config.endpoint
    scope = config.scope
    return ConnectorOperationV1(
        operation=cast(Any, operation),
        organization_id=config.organization_id,
        source_id=config.source_id,
        config_version_id=config.config_version_id,
        discovery_run_id=operation_id if operation == "DISCOVER_STRUCTURE" else None,
        operation_id=operation_id,
        adapter_pin=M02AdapterPinV1.model_validate(config.adapter_pin),
        endpoint=PostgreSQLEndpointV1(
            host=str(endpoint["host"]),
            port=int(endpoint["port"]),
            database=str(endpoint["database"]),
            tls_mode=cast(Any, endpoint["tls_mode"]),
        ),
        credential_ref_id=config.credential_ref_id,
        include_schemas=tuple(str(item) for item in scope.get("include_schemas", ["public"])),
        page_size=1000,
        page_sequence=sequence,
        cursor=cursor,
    )


def _failed_step_order(category: str | None) -> int:
    if category is None:
        return 7
    return {
        "CONFIG": 2,
        "DNS": 3,
        "NETWORK": 3,
        "TIMEOUT": 3,
        "TLS": 4,
        "AUTHENTICATION": 5,
        "AUTHORIZATION": 6,
    }.get(category, 7)


def _health(category: str | None) -> str:
    return {
        None: "HEALTHY",
        "CONFIG": "MISCONFIGURED",
        "DNS": "UNREACHABLE",
        "NETWORK": "UNREACHABLE",
        "TIMEOUT": "UNREACHABLE",
        "TLS": "TLS_FAILED",
        "AUTHENTICATION": "AUTH_FAILED",
        "AUTHORIZATION": "PERMISSION_DENIED",
        "RATE_LIMIT": "RATE_LIMITED",
    }.get(category, "DEGRADED")


def _step_projection(
    row: ValidationStepResultRow, requested_at: datetime, completed_at: datetime | None
) -> dict[str, Any]:
    return {
        "name": row.step_name,
        "order": row.step_order,
        "status": row.status,
        "started_at": requested_at.isoformat(),
        "completed_at": completed_at.isoformat() if completed_at else None,
        "attempt_count": row.attempt,
        "evidence": row.evidence,
        "truncated": row.truncated,
        "original_size": row.evidence_size,
        "error_code": row.error_code,
    }


def _manifest_items(content: dict[str, Any]) -> list[dict[str, Any]]:
    structure = cast(dict[str, Any], content.get("canonical_structure", {}))
    return list(cast(list[dict[str, Any]], structure.get("items", [])))


def _manifest_content(
    config: OperationalSourceConfigV1,
    candidate: ManifestCandidateRow,
    manifest_id: UUID,
    version: int,
    validation_run_id: UUID,
    now: datetime,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "manifest_id": str(manifest_id),
        "manifest_version": version,
        "organization_id": config.organization_id,
        "source_id": str(config.source_id),
        "source_type": config.source_type,
        "config_version_id": str(config.config_version_id),
        "config_version_no": config.config_version_no,
        "config_hash": config.config_hash,
        "adapter_pin": config.adapter_pin,
        "sanitized_scope": {
            "entries": [],
            "namespaces": list(config.scope.get("include_schemas", [])),
            "paths": [],
            "resource_patterns": [],
            "operation_ids": [],
        },
        "capabilities": list(REFERENCE_CAPABILITIES),
        "protocol_revision": None,
        "discovery_run_id": str(candidate.discovery_run_id),
        "canonical_structure": candidate.structure,
        "structure_fingerprint": candidate.fingerprint,
        "fingerprint_algorithm": "sha256-canonical-json-v1",
        "discovery_policy_version": POLICY_VERSION,
        "change_type": candidate.change_type,
        "provenance": {
            "validation_run_id": str(validation_run_id),
            "discovery_run_id": str(candidate.discovery_run_id),
            "discovery_attempt": 1,
            "candidate_id": str(candidate.candidate_id),
            "config_hash": config.config_hash,
            "adapter_checksum": config.adapter_pin["checksum"],
            "fingerprint_algorithm": "sha256-canonical-json-v1",
            "validation_policy_version": POLICY_VERSION,
            "discovery_policy_version": POLICY_VERSION,
        },
        "generated_at": now.isoformat(),
        "status": "CURRENT",
        "superseded_at": None,
    }


def _reference_binding(
    config: OperationalSourceConfigV1,
    manifest_id: UUID,
    manifest_version: int,
    reference_id: UUID,
    now: datetime,
) -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "reference_id": str(reference_id),
        "aggregate_version": 1,
        "organization_id": config.organization_id,
        "source_id": str(config.source_id),
        "config_version_id": str(config.config_version_id),
        "manifest_id": str(manifest_id),
        "manifest_version": manifest_version,
        "adapter_pin": config.adapter_pin,
        "public_connection": {
            "host": config.endpoint.get("host"),
            "port": config.endpoint.get("port"),
            "database": config.endpoint.get("database"),
            "base_url": None,
            "bucket": None,
            "drive_id": None,
            "server_name": None,
        },
        "sanitized_scope": {
            "entries": [],
            "namespaces": list(config.scope.get("include_schemas", [])),
            "paths": [],
            "resource_patterns": [],
            "operation_ids": [],
        },
        "credential_ref_id": str(config.credential_ref_id),
        "tls_profile_ref_id": config.tls_profile_ref,
        "capabilities": list(REFERENCE_CAPABILITIES),
        "issued_at": now.isoformat(),
        "expires_at": (now + timedelta(hours=24)).isoformat(),
        "status": "ACTIVE",
        "revoked_at": None,
        "revoke_reason": None,
    }


def _reference_projection(row: ReadReferenceRow) -> dict[str, Any]:
    value = dict(row.binding)
    value["aggregate_version"] = row.aggregate_version
    value["status"] = row.status
    value["expires_at"] = row.expires_at.isoformat()
    if row.status == "REVOKED":
        value["revoked_at"] = value.get("revoked_at") or row.issued_at.isoformat()
        value["revoke_reason"] = row.terminal_reason
    return value


def _encode_cursor(version: int) -> str:
    return base64.urlsafe_b64encode(str(version).encode()).decode().rstrip("=")


def _decode_cursor(value: str) -> int:
    try:
        return int(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)).decode())
    except (ValueError, UnicodeDecodeError) as error:
        raise M03WorkflowError(422, "manifest cursor is invalid") from error
