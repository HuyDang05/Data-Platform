"""ProcessingPlan v1 HTTP contract."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from data_platform.layer1.contracts.v7.common import StrictLayer1V7Contract
from data_platform.layer1.domain.processing_plan import ProcessingPlan
from data_platform.layer1.domain.publication_states import CatalogTrustState, ProcessingPlanStatus

_SCOPED_PATTERN = r"^[a-z0-9][a-z0-9-]*$"


class CatalogRefView(StrictLayer1V7Contract):
    external_id: str = Field(min_length=1, max_length=256)
    catalog_fqn: str = Field(min_length=1, max_length=512)
    catalog_kind: Literal["TABLE", "CONTAINER", "API", "CUSTOM"]
    external_version: str | None = None
    etag: str | None = None


class QualityGateView(StrictLayer1V7Contract):
    gate: str = Field(min_length=1, max_length=64)
    expectation: str = Field(min_length=1, max_length=256)


class ProcessingPlanView(StrictLayer1V7Contract):
    processing_plan_id: UUID
    processing_plan_version: int = Field(ge=1)
    schema_version: Literal["1.0"] = "1.0"
    tenant_id: str = Field(pattern=_SCOPED_PATTERN)
    asset_id: UUID
    asset_version: int = Field(ge=1)
    asset_type: str
    trust_state: CatalogTrustState
    catalog_ref: CatalogRefView
    created_at: datetime
    correlation_id: UUID
    plan_fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    status: ProcessingPlanStatus
    source_id: UUID
    source_type: str
    raw_reference: str
    recommended_processors: tuple[str, ...]
    pii_summary: tuple[str, ...] = ()
    quality_gates: tuple[QualityGateView, ...] = ()

    @field_validator("created_at")
    @classmethod
    def timestamps_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp must be timezone-aware")
        return value.astimezone(UTC)


def processing_plan_view(plan: ProcessingPlan) -> ProcessingPlanView:
    ref = plan.catalog_ref or {}
    kind = str(ref.get("catalog_kind") or "TABLE")
    if kind not in {"TABLE", "CONTAINER", "API", "CUSTOM"}:
        kind = "TABLE"
    return ProcessingPlanView(
        processing_plan_id=plan.processing_plan_id,
        processing_plan_version=plan.processing_plan_version,
        tenant_id=plan.tenant_id,
        asset_id=plan.asset_id,
        asset_version=plan.asset_version,
        asset_type=plan.asset_type,
        trust_state=plan.trust_state,
        catalog_ref=CatalogRefView(
            external_id=str(ref.get("external_id") or "pending"),
            catalog_fqn=str(ref.get("catalog_fqn") or "pending"),
            catalog_kind=kind,  # type: ignore[arg-type]
            external_version=(
                ref.get("external_version")
                if isinstance(ref.get("external_version"), str)
                else None
            ),
            etag=ref.get("etag") if isinstance(ref.get("etag"), str) else None,
        ),
        created_at=plan.created_at,
        correlation_id=plan.correlation_id,
        plan_fingerprint=plan.plan_fingerprint,
        status=plan.status,
        source_id=plan.source_id,
        source_type=plan.source_type,
        raw_reference=plan.raw_reference,
        recommended_processors=plan.recommended_processors,
        pii_summary=plan.pii_summary,
        quality_gates=tuple(
            QualityGateView(
                gate=str(item.get("gate", "")),
                expectation=str(item.get("expectation", "")),
            )
            for item in plan.quality_gates
        ),
    )
