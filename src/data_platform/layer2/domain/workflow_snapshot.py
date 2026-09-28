"""Immutable workflow snapshot captured at PLANNED/QUEUED."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import NoReturn, Protocol
from uuid import UUID

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.inbox import PublishedAssetEvent
from data_platform.layer2.domain.processing_run import PlanLike


class SnapshotPolicy(Protocol):
    @property
    def workflow_definition_version(self) -> str: ...

    @property
    def policy_version(self) -> str: ...


@dataclass(frozen=True, slots=True)
class WorkflowSnapshot:
    snapshot_id: UUID
    tenant_id: str
    run_id: UUID
    origin_event_id: UUID
    processing_plan_id: UUID
    processing_plan_version: int
    plan_fingerprint: str
    asset_id: UUID
    asset_version: int
    asset_type: str
    route: str
    recommended_processors: tuple[str, ...]
    workflow_definition_version: str
    policy_version: str
    correlation_id: UUID
    raw_reference: str | None
    created_at: datetime


def create_workflow_snapshot(
    *,
    snapshot_id: UUID,
    event: PublishedAssetEvent,
    plan: PlanLike,
    run_id: UUID,
    route: str,
    policy: SnapshotPolicy,
    now: datetime,
) -> WorkflowSnapshot:
    return WorkflowSnapshot(
        snapshot_id=snapshot_id,
        tenant_id=event.tenant_id,
        run_id=run_id,
        origin_event_id=event.event_id,
        processing_plan_id=plan.processing_plan_id,
        processing_plan_version=plan.processing_plan_version,
        plan_fingerprint=plan.plan_fingerprint,
        asset_id=plan.asset_id,
        asset_version=plan.asset_version,
        asset_type=plan.asset_type,
        route=route,
        recommended_processors=tuple(plan.recommended_processors),
        workflow_definition_version=policy.workflow_definition_version,
        policy_version=policy.policy_version,
        correlation_id=event.correlation_id,
        raw_reference=plan.raw_reference,
        created_at=now,
    )


def reject_snapshot_mutation() -> NoReturn:
    raise Layer2Error(
        Layer2ErrorCode.L2_INTERNAL_ERROR,
        "Workflow snapshot cannot change after it is planned",
    )


def replace_workflow_snapshot(snapshot: WorkflowSnapshot, **_changes: object) -> NoReturn:
    del snapshot
    reject_snapshot_mutation()
