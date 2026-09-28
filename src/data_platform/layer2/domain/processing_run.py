"""ProcessingRun identity after event/plan reconciliation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.inbox import PublishedAssetEvent
from data_platform.layer2.domain.routing import STRUCTURED_EXTRACTION
from data_platform.layer2.domain.run_states import ProcessingRunStatus, assert_f008_run_status

_FINGERPRINT = re.compile(r"^[a-f0-9]{64}$")
_SUPPORTED_PLAN_SCHEMA = "1.0"


class CatalogRefLike(Protocol):
    catalog_fqn: str


class PlanLike(Protocol):
    tenant_id: str
    asset_id: UUID
    asset_version: int
    asset_type: str
    trust_state: str
    status: str
    processing_plan_id: UUID
    processing_plan_version: int
    plan_fingerprint: str
    source_id: UUID
    source_type: str
    raw_reference: str
    recommended_processors: tuple[str, ...]
    catalog_ref: CatalogRefLike
    schema_version: str


@dataclass(frozen=True, slots=True)
class ReconciledHandoff:
    tenant_id: str
    asset_id: UUID
    asset_version: int
    processing_plan_id: UUID
    processing_plan_version: int
    catalog_fqn: str


@dataclass(frozen=True, slots=True)
class ProcessingRun:
    run_id: UUID
    tenant_id: str
    origin_event_id: UUID
    processing_plan_id: UUID
    processing_plan_version: int
    plan_fingerprint: str
    asset_id: UUID
    asset_version: int
    asset_type: str
    source_id: UUID
    source_type: str
    route: str
    status: ProcessingRunStatus
    correlation_id: UUID
    workflow_snapshot_id: UUID | None
    error_code: str | None
    created_at: datetime
    updated_at: datetime


def reconcile_handoff(event: PublishedAssetEvent, plan: PlanLike) -> ReconciledHandoff:
    if getattr(plan, "schema_version", _SUPPORTED_PLAN_SCHEMA) != _SUPPORTED_PLAN_SCHEMA:
        raise Layer2Error(
            Layer2ErrorCode.L2_SCHEMA_VERSION_UNSUPPORTED,
            "ProcessingPlan schema_version is not supported",
        )
    if event.tenant_id != plan.tenant_id:
        raise Layer2Error(
            Layer2ErrorCode.L2_TENANT_MISMATCH,
            "Tenant does not match ProcessingPlan",
        )
    if event.asset_id != plan.asset_id:
        raise Layer2Error(
            Layer2ErrorCode.L2_ASSET_ID_MISMATCH, "Asset id does not match ProcessingPlan"
        )
    if event.asset_version != plan.asset_version:
        raise Layer2Error(
            Layer2ErrorCode.L2_ASSET_VERSION_MISMATCH,
            "Asset version does not match ProcessingPlan",
        )
    if event.processing_plan_id != plan.processing_plan_id:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Processing plan id does not match the event",
        )
    if event.processing_plan_version != plan.processing_plan_version:
        raise Layer2Error(
            Layer2ErrorCode.L2_PLAN_VERSION_MISMATCH,
            "Processing plan version does not match the event",
        )
    if event.catalog_ref != plan.catalog_ref.catalog_fqn:
        raise Layer2Error(
            Layer2ErrorCode.L2_CATALOG_REFERENCE_MISMATCH,
            "Catalog reference does not match ProcessingPlan",
        )
    if event.trust_state != plan.trust_state:
        raise Layer2Error(
            Layer2ErrorCode.L2_CONTRACT_INVALID,
            "Trust state on the event does not match the plan",
        )
    if plan.trust_state != "VERIFIED":
        raise Layer2Error(
            Layer2ErrorCode.L2_TRUST_STATE_BLOCKED,
            "Only VERIFIED plans can be queued in F008",
        )
    if plan.status != "READY":
        raise Layer2Error(
            Layer2ErrorCode.L2_PLAN_NOT_READY,
            "ProcessingPlan is not READY",
        )
    if _FINGERPRINT.fullmatch(plan.plan_fingerprint) is None:
        raise Layer2Error(
            Layer2ErrorCode.L2_PLAN_FINGERPRINT_INVALID,
            "plan_fingerprint must be sha256 hex",
        )
    return ReconciledHandoff(
        tenant_id=plan.tenant_id,
        asset_id=plan.asset_id,
        asset_version=plan.asset_version,
        processing_plan_id=plan.processing_plan_id,
        processing_plan_version=plan.processing_plan_version,
        catalog_fqn=plan.catalog_ref.catalog_fqn,
    )


def create_queued_run(
    event: PublishedAssetEvent,
    plan: PlanLike,
    *,
    route: str,
    now: datetime,
    snapshot_id: UUID,
) -> ProcessingRun:
    if route != STRUCTURED_EXTRACTION:
        raise Layer2Error(
            Layer2ErrorCode.L2_PROCESSOR_UNSUPPORTED,
            "F008 can only queue STRUCTURED_EXTRACTION",
        )
    status = ProcessingRunStatus.QUEUED
    assert_f008_run_status(status.value)
    return ProcessingRun(
        run_id=uuid4(),
        tenant_id=event.tenant_id,
        origin_event_id=event.event_id,
        processing_plan_id=plan.processing_plan_id,
        processing_plan_version=plan.processing_plan_version,
        plan_fingerprint=plan.plan_fingerprint,
        asset_id=plan.asset_id,
        asset_version=plan.asset_version,
        asset_type=plan.asset_type,
        source_id=plan.source_id,
        source_type=plan.source_type,
        route=route,
        status=status,
        correlation_id=event.correlation_id,
        workflow_snapshot_id=snapshot_id,
        error_code=None,
        created_at=now,
        updated_at=now,
    )


def create_blocked_run(
    event: PublishedAssetEvent,
    plan: PlanLike,
    *,
    now: datetime,
    error_code: str,
    route: str | None = None,
) -> ProcessingRun:
    status = ProcessingRunStatus.BLOCKED
    assert_f008_run_status(status.value)
    fingerprint = plan.plan_fingerprint
    if _FINGERPRINT.fullmatch(fingerprint) is None:
        fingerprint = "0" * 64
    return ProcessingRun(
        run_id=uuid4(),
        tenant_id=event.tenant_id,
        origin_event_id=event.event_id,
        processing_plan_id=plan.processing_plan_id,
        processing_plan_version=plan.processing_plan_version,
        plan_fingerprint=fingerprint,
        asset_id=plan.asset_id,
        asset_version=plan.asset_version,
        asset_type=plan.asset_type,
        source_id=plan.source_id,
        source_type=plan.source_type,
        route=route or "",
        status=status,
        correlation_id=event.correlation_id,
        workflow_snapshot_id=None,
        error_code=error_code,
        created_at=now,
        updated_at=now,
    )
