"""Ingest a public layer1.asset.published event into a QUEUED ProcessingRun."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, is_dataclass
from typing import Protocol, cast
from uuid import UUID, uuid4

from data_platform.layer2.application.intake_metrics import IntakeMetrics
from data_platform.layer2.application.ports.intake_audit import IntakeSecurityRecorder
from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.application.ports.processing_plan_reader import ProcessingPlanReader
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.event_hash import event_payload_sha256
from data_platform.layer2.domain.inbox import PublishedAssetEvent, parse_published_event
from data_platform.layer2.domain.outbox import enqueue_structured_extraction_command
from data_platform.layer2.domain.processing_run import (
    PlanLike,
    ProcessingRun,
    create_blocked_run,
    create_queued_run,
    reconcile_handoff,
)
from data_platform.layer2.domain.routing import RoutePolicy, route_intake
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.layer2.domain.safety import assert_no_forbidden_keys
from data_platform.layer2.domain.workflow_snapshot import (
    SnapshotPolicy,
    WorkflowSnapshot,
    create_workflow_snapshot,
)
from data_platform.shared.kernel.clock import Clock

_BLOCKED_CODES = frozenset(
    {
        Layer2ErrorCode.L2_TENANT_MISMATCH,
        Layer2ErrorCode.L2_ASSET_ID_MISMATCH,
        Layer2ErrorCode.L2_ASSET_VERSION_MISMATCH,
        Layer2ErrorCode.L2_PLAN_VERSION_MISMATCH,
        Layer2ErrorCode.L2_CATALOG_REFERENCE_MISMATCH,
        Layer2ErrorCode.L2_PLAN_NOT_READY,
        Layer2ErrorCode.L2_TRUST_STATE_BLOCKED,
        Layer2ErrorCode.L2_PLAN_FINGERPRINT_INVALID,
        Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
        Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED,
        Layer2ErrorCode.L2_CONTRACT_INVALID,
    }
)


class IntakePolicyLike(RoutePolicy, SnapshotPolicy, Protocol):
    pass


@dataclass(frozen=True, slots=True)
class IntakeResult:
    run_id: UUID
    status: ProcessingRunStatus
    snapshot_id: UUID
    correlation_id: UUID
    created: bool
    inbox_status: InboxStatus


class IngestPublishedAsset:
    def __init__(
        self,
        store: IntakeStore,
        plan_reader: ProcessingPlanReader,
        policy: IntakePolicyLike,
        clock: Clock,
        *,
        audit: IntakeSecurityRecorder | None = None,
        metrics: IntakeMetrics | None = None,
    ) -> None:
        self._store = store
        self._plan_reader = plan_reader
        self._policy = policy
        self._clock = clock
        self._audit = audit
        self.metrics = metrics or IntakeMetrics()

    def execute(self, event_payload: Mapping[str, object]) -> IntakeResult:
        attempts = 0
        try:
            event = parse_published_event(event_payload)
        except Layer2Error as error:
            self._reject_envelope(event_payload, error)
            raise
        digest = event_payload_sha256(event_payload)
        with self._store.transaction() as unit:
            existing = unit.get_inbox(event.tenant_id, event.event_id)
            if existing is None:
                unit.upsert_inbox(
                    tenant_id=event.tenant_id,
                    event_id=event.event_id,
                    event_type=event.event_type,
                    schema_version=event.schema_version,
                    payload_sha256=digest,
                    correlation_id=event.correlation_id,
                    processing_plan_id=event.processing_plan_id,
                    processing_plan_version=event.processing_plan_version,
                    status=InboxStatus.RECEIVED,
                )
                self.metrics.received += 1
                existing = unit.get_inbox(event.tenant_id, event.event_id)
            if existing is None:
                raise Layer2Error(
                    Layer2ErrorCode.L2_INTERNAL_ERROR,
                    "Inbox row was not visible after upsert",
                )
            stored_hash = str(existing["payload_sha256"])
            if stored_hash != digest:
                run_id = existing.get("run_id")
                linked = UUID(str(run_id)) if run_id is not None else None
                self._record_conflict(
                    tenant_id=event.tenant_id,
                    correlation_id=event.correlation_id,
                    event_id=event.event_id,
                    run_id=linked,
                )
                raise Layer2Error(
                    Layer2ErrorCode.L2_IDEMPOTENCY_CONFLICT,
                    "Published event payload does not match the stored delivery hash",
                )
            if str(existing.get("status")) in {
                InboxStatus.REJECTED.value,
                InboxStatus.FAILED.value,
            }:
                raise Layer2Error(
                    str(existing.get("error_code") or Layer2ErrorCode.L2_CONTRACT_INVALID),
                    "Published event was previously rejected",
                )
            run_id = existing.get("run_id")
            if run_id is not None:
                run_row = unit.get_run(event.tenant_id, UUID(str(run_id)))
                if run_row is not None:
                    unit.attach_inbox(
                        tenant_id=event.tenant_id,
                        event_id=event.event_id,
                        run_id=UUID(str(run_id)),
                        status=InboxStatus.DEDUPLICATED,
                    )
                    self.metrics.deduplicated += 1
                    return _result_from_run(run_row, created=False)
            attempts = unit.record_plan_read_attempt(event.tenant_id, event.event_id)

        try:
            plan = _read_plan(
                self._plan_reader,
                event.tenant_id,
                event.processing_plan_id,
                event.processing_plan_version,
            )
        except Layer2Error as error:
            raise self._plan_read_outcome(event, error, attempts) from error
        try:
            _assert_plan_safe(plan)
            reconcile_handoff(event, plan)
            route = route_intake(plan, self._policy)
        except Layer2Error as error:
            if error.code in _BLOCKED_CODES:
                self._persist_blocked(event, plan, error)
            raise
        now = self._clock.now()
        snapshot_id = uuid4()
        run = create_queued_run(event, plan, route=route, now=now, snapshot_id=snapshot_id)
        snapshot = create_workflow_snapshot(
            snapshot_id=snapshot_id,
            event=event,
            plan=plan,
            run_id=run.run_id,
            route=route,
            policy=self._policy,
            now=now,
        )
        step = {
            "step_id": uuid4(),
            "tenant_id": run.tenant_id,
            "run_id": run.run_id,
            "step_key": route,
            "status": "QUEUED",
            "created_at": now,
        }
        outbox = enqueue_structured_extraction_command(
            tenant_id=run.tenant_id,
            run_id=run.run_id,
            route=route,
            correlation_id=run.correlation_id,
            created_at=now,
        )
        with self._store.transaction() as unit:
            created = unit.persist_queued_intake(
                inbox_event_id=event.event_id,
                run=_run_row(run),
                snapshot=_snapshot_row(snapshot),
                step=step,
                outbox=outbox,
            )
            stored = unit.get_run_by_plan(
                event.tenant_id, event.processing_plan_id, event.processing_plan_version
            )
            if stored is None:
                raise Layer2Error(
                    Layer2ErrorCode.L2_INTERNAL_ERROR,
                    "ProcessingRun was not visible after persist",
                )
            if created:
                self.metrics.accepted += 1
                self.metrics.queued_runs += 1
            else:
                self.metrics.deduplicated += 1
            return _result_from_run(stored, created=created)

    def _persist_blocked(self, event: object, plan: object, error: Layer2Error) -> None:
        if not isinstance(event, PublishedAssetEvent):
            return
        run = create_blocked_run(
            event,
            plan,  # type: ignore[arg-type]
            now=self._clock.now(),
            error_code=str(error.code),
        )
        with self._store.transaction() as unit:
            unit.persist_blocked_intake(inbox_event_id=event.event_id, run=_run_row(run))
        self.metrics.blocked += 1

    def _plan_read_outcome(
        self, event: PublishedAssetEvent, error: Layer2Error, attempts: int
    ) -> Layer2Error:
        max_attempts = int(getattr(self._policy, "max_plan_read_attempts", 2) or 2)
        exhausted = error.retryable and attempts >= max_attempts
        terminal = (not error.retryable) or exhausted
        if terminal:
            with self._store.transaction() as unit:
                unit.attach_inbox(
                    tenant_id=event.tenant_id,
                    event_id=event.event_id,
                    run_id=None,
                    status=InboxStatus.FAILED,
                    error_code=str(error.code),
                )
            self.metrics.failed += 1
        if exhausted:
            self.metrics.retry_exhausted += 1
            return Layer2Error(
                Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE,
                "ProcessingPlan could not be read",
                retryable=False,
            )
        return error

    def _reject_envelope(self, payload: Mapping[str, object], error: Layer2Error) -> None:
        tenant = payload.get("tenant_id")
        raw_event_id = payload.get("event_id")
        raw_correlation = payload.get("correlation_id")
        if not isinstance(tenant, str) or raw_event_id is None:
            return
        try:
            event_id = UUID(str(raw_event_id))
            correlation_id = UUID(str(raw_correlation)) if raw_correlation is not None else uuid4()
            digest = event_payload_sha256(payload)
        except (TypeError, ValueError):
            return
        plan_id = payload.get("processing_plan_id")
        plan_version = payload.get("processing_plan_version")
        parsed_plan_id: UUID | None
        parsed_version: int | None
        try:
            parsed_plan_id = UUID(str(plan_id)) if plan_id is not None else None
            parsed_version = int(str(plan_version)) if plan_version is not None else None
        except (TypeError, ValueError):
            parsed_plan_id = None
            parsed_version = None
        with self._store.transaction() as unit:
            unit.upsert_inbox(
                tenant_id=tenant,
                event_id=event_id,
                event_type=str(payload.get("event_type") or "layer1.asset.published"),
                schema_version=str(payload.get("schema_version") or ""),
                payload_sha256=digest,
                correlation_id=correlation_id,
                processing_plan_id=parsed_plan_id,
                processing_plan_version=parsed_version,
                status=InboxStatus.RECEIVED,
            )
            unit.attach_inbox(
                tenant_id=tenant,
                event_id=event_id,
                run_id=None,
                status=InboxStatus.REJECTED,
                error_code=str(error.code),
            )
        self.metrics.received += 1
        self.metrics.rejected += 1

    def _record_conflict(
        self,
        *,
        tenant_id: str,
        correlation_id: UUID,
        event_id: UUID,
        run_id: UUID | None,
    ) -> None:
        if self._audit is None:
            return
        self._audit.record_idempotency_conflict(
            tenant_id=tenant_id,
            correlation_id=correlation_id,
            event_id=event_id,
            run_id=run_id,
        )


def _read_plan(
    reader: ProcessingPlanReader,
    tenant_id: str,
    plan_id: UUID,
    version: int,
) -> PlanLike:
    try:
        plan = reader.read(tenant_id, plan_id, version=version)
    except Layer2Error:
        raise
    except Exception as error:
        raise Layer2Error(
            Layer2ErrorCode.L2_PLAN_READ_UNAVAILABLE,
            "ProcessingPlan could not be read",
            retryable=True,
        ) from error
    if plan is None:
        raise Layer2Error(
            Layer2ErrorCode.L2_PLAN_NOT_FOUND,
            "ProcessingPlan was not found for the published version",
        )
    return cast(PlanLike, plan)


def _assert_plan_safe(plan: object) -> None:
    if is_dataclass(plan) and not isinstance(plan, type):
        assert_no_forbidden_keys(asdict(plan))
        return
    if isinstance(plan, Mapping):
        assert_no_forbidden_keys(plan)


def _result_from_run(run_row: Mapping[str, object], *, created: bool) -> IntakeResult:
    snapshot = run_row.get("workflow_snapshot_id")
    return IntakeResult(
        run_id=UUID(str(run_row["run_id"])),
        status=ProcessingRunStatus(str(run_row["status"])),
        snapshot_id=UUID(str(snapshot or uuid4())),
        correlation_id=UUID(str(run_row["correlation_id"])),
        created=created,
        inbox_status=InboxStatus.ACCEPTED if created else InboxStatus.DEDUPLICATED,
    )


def _run_row(run: ProcessingRun) -> dict[str, object]:
    return {
        "run_id": run.run_id,
        "tenant_id": run.tenant_id,
        "origin_event_id": run.origin_event_id,
        "processing_plan_id": run.processing_plan_id,
        "processing_plan_version": run.processing_plan_version,
        "plan_fingerprint": run.plan_fingerprint,
        "asset_id": run.asset_id,
        "asset_version": run.asset_version,
        "asset_type": run.asset_type,
        "source_id": run.source_id,
        "source_type": run.source_type,
        "route": run.route,
        "status": run.status.value,
        "correlation_id": run.correlation_id,
        "workflow_snapshot_id": run.workflow_snapshot_id,
        "error_code": run.error_code,
        "created_at": run.created_at,
        "updated_at": run.updated_at,
    }


def _snapshot_row(snapshot: WorkflowSnapshot) -> dict[str, object]:
    return {
        "snapshot_id": snapshot.snapshot_id,
        "tenant_id": snapshot.tenant_id,
        "run_id": snapshot.run_id,
        "origin_event_id": snapshot.origin_event_id,
        "processing_plan_id": snapshot.processing_plan_id,
        "processing_plan_version": snapshot.processing_plan_version,
        "plan_fingerprint": snapshot.plan_fingerprint,
        "asset_id": snapshot.asset_id,
        "asset_version": snapshot.asset_version,
        "asset_type": snapshot.asset_type,
        "route": snapshot.route,
        "recommended_processors": list(snapshot.recommended_processors),
        "workflow_definition_version": snapshot.workflow_definition_version,
        "policy_version": snapshot.policy_version,
        "correlation_id": snapshot.correlation_id,
        "raw_reference": snapshot.raw_reference,
        "created_at": snapshot.created_at,
    }
