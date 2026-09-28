"""Ingest a public layer1.asset.published event into a QUEUED ProcessingRun."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID, uuid4

from data_platform.layer2.application.ports.intake_store import IntakeStore
from data_platform.layer2.application.ports.processing_plan_reader import ProcessingPlanReader
from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.event_hash import event_payload_sha256
from data_platform.layer2.domain.inbox import parse_published_event
from data_platform.layer2.domain.processing_run import (
    ProcessingRun,
    create_queued_run,
    reconcile_handoff,
)
from data_platform.layer2.domain.routing import RoutePolicy, route_intake
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.layer2.domain.workflow_snapshot import (
    SnapshotPolicy,
    WorkflowSnapshot,
    create_workflow_snapshot,
)
from data_platform.shared.kernel.clock import Clock


class IntakePolicyLike(RoutePolicy, SnapshotPolicy, Protocol):
    pass


@dataclass(frozen=True, slots=True)
class IntakeResult:
    run_id: UUID
    status: ProcessingRunStatus
    snapshot_id: UUID
    correlation_id: UUID
    created: bool


class IngestPublishedAsset:
    def __init__(
        self,
        store: IntakeStore,
        plan_reader: ProcessingPlanReader,
        policy: IntakePolicyLike,
        clock: Clock,
    ) -> None:
        self._store = store
        self._plan_reader = plan_reader
        self._policy = policy
        self._clock = clock

    def execute(self, event_payload: Mapping[str, object]) -> IntakeResult:
        event = parse_published_event(event_payload)
        digest = event_payload_sha256(event_payload)
        with self._store.transaction() as unit:
            existing = unit.get_inbox(event.tenant_id, event.event_id)
            if existing is not None and existing.get("run_id") is not None:
                run_row = unit.get_run(event.tenant_id, UUID(str(existing["run_id"])))
                if run_row is not None:
                    return IntakeResult(
                        run_id=UUID(str(run_row["run_id"])),
                        status=ProcessingRunStatus(str(run_row["status"])),
                        snapshot_id=UUID(str(run_row.get("workflow_snapshot_id") or uuid4())),
                        correlation_id=UUID(str(run_row["correlation_id"])),
                        created=False,
                    )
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
        try:
            plan = self._plan_reader.read(
                event.tenant_id,
                event.processing_plan_id,
                version=event.processing_plan_version,
            )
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
        reconcile_handoff(event, plan)
        route = route_intake(plan, self._policy)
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
        outbox = {
            "command_id": uuid4(),
            "tenant_id": run.tenant_id,
            "run_id": run.run_id,
            "command_type": "enqueue_structured_extraction",
            "payload": {
                "run_id": str(run.run_id),
                "tenant_id": run.tenant_id,
                "route": route,
                "correlation_id": str(run.correlation_id),
            },
            "state": "PENDING",
            "correlation_id": run.correlation_id,
            "created_at": now,
        }
        with self._store.transaction() as unit:
            unit.persist_queued_intake(
                inbox_event_id=event.event_id,
                run=_run_row(run),
                snapshot=_snapshot_row(snapshot),
                step=step,
                outbox=outbox,
            )
        return IntakeResult(
            run_id=run.run_id,
            status=run.status,
            snapshot_id=snapshot.snapshot_id,
            correlation_id=run.correlation_id,
            created=True,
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
