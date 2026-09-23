"""ProcessingPlan v1 domain. READY only after catalog success; no credentials."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_projection import fingerprint_projection
from data_platform.layer1.domain.publication_states import CatalogTrustState, ProcessingPlanStatus

SCHEMA_VERSION = "1.0"
_SECRET_KEYS = frozenset(
    {
        "password",
        "token",
        "api_key",
        "secret",
        "credential",
        "bearer",
        "refresh_token",
        "private_key",
        "secret_ref",
    }
)


def _reject_secrets(payload: Mapping[str, Any]) -> None:
    for key, value in payload.items():
        if str(key).casefold() in _SECRET_KEYS:
            raise PublicationContractError(
                Layer1V7ErrorCode.PROCESSING_PLAN_INVALID,
                "ProcessingPlan must not contain credentials",
            )
        if isinstance(value, dict):
            _reject_secrets(value)
        elif isinstance(value, (list, tuple)):
            for item in value:
                if isinstance(item, dict):
                    _reject_secrets(item)


@dataclass(frozen=True, slots=True)
class ProcessingPlan:
    processing_plan_id: UUID
    processing_plan_version: int
    schema_version: str
    tenant_id: str
    asset_id: UUID
    asset_version: int
    asset_type: str
    trust_state: CatalogTrustState
    catalog_ref: Mapping[str, object] | None
    created_at: datetime
    correlation_id: UUID
    plan_fingerprint: str
    status: ProcessingPlanStatus
    source_id: UUID
    source_type: str
    raw_reference: str
    recommended_processors: tuple[str, ...]
    pii_summary: tuple[str, ...] = ()
    quality_gates: tuple[Mapping[str, str], ...] = ()

    def mark_ready(self, catalog_ref: Mapping[str, object]) -> ProcessingPlan:
        if self.status is not ProcessingPlanStatus.DRAFT:
            raise PublicationContractError(
                Layer1V7ErrorCode.PROCESSING_PLAN_NOT_READY,
                "Only a DRAFT plan can become READY",
            )
        missing = {"external_id", "catalog_fqn", "catalog_kind"} - set(catalog_ref)
        if missing:
            raise PublicationContractError(
                Layer1V7ErrorCode.PROCESSING_PLAN_INVALID,
                "READY plan requires a catalog reference after catalog success",
            )
        _reject_secrets(catalog_ref)
        return replace(self, status=ProcessingPlanStatus.READY, catalog_ref=dict(catalog_ref))

    def supersede(self) -> ProcessingPlan:
        if self.status is ProcessingPlanStatus.SUPERSEDED:
            return self
        if self.status not in {
            ProcessingPlanStatus.READY,
            ProcessingPlanStatus.STALE,
            ProcessingPlanStatus.DRAFT,
        }:
            raise PublicationContractError(
                Layer1V7ErrorCode.PROCESSING_PLAN_INVALID,
                "Plan cannot be superseded from the current status",
            )
        return replace(self, status=ProcessingPlanStatus.SUPERSEDED)

    def mark_stale(self) -> ProcessingPlan:
        if self.status is ProcessingPlanStatus.STALE:
            return self
        if self.status not in {ProcessingPlanStatus.READY, ProcessingPlanStatus.DRAFT}:
            raise PublicationContractError(
                Layer1V7ErrorCode.PROCESSING_PLAN_INVALID,
                "Plan cannot be marked STALE from the current status",
            )
        return replace(self, status=ProcessingPlanStatus.STALE)


def create_processing_plan(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    asset_type: str,
    trust_state: CatalogTrustState,
    source_id: UUID,
    source_type: str,
    raw_reference: str,
    recommended_processors: Sequence[str],
    correlation_id: UUID,
    created_at: datetime,
    extra: Mapping[str, object] | None = None,
    plan_id: UUID | None = None,
    schema_version: str = SCHEMA_VERSION,
    pii_summary: Sequence[str] = (),
    quality_gates: Sequence[Mapping[str, str]] = (),
) -> ProcessingPlan:
    if schema_version != SCHEMA_VERSION:
        raise PublicationContractError(
            Layer1V7ErrorCode.CONTRACT_VERSION_UNSUPPORTED,
            "Unsupported ProcessingPlan schema version",
        )
    if extra:
        _reject_secrets(extra)
    _reject_secrets({"pii_summary": list(pii_summary), "quality_gates": list(quality_gates)})
    processors = tuple(recommended_processors)
    if not processors:
        raise PublicationContractError(
            Layer1V7ErrorCode.PROCESSING_PLAN_INVALID,
            "ProcessingPlan requires recommended_processors",
        )
    body = {
        "tenant_id": tenant_id,
        "asset_id": str(asset_id),
        "asset_version": asset_version,
        "asset_type": asset_type,
        "source_id": str(source_id),
        "raw_reference": raw_reference,
        "recommended_processors": list(processors),
        "pii_summary": list(pii_summary),
    }
    return ProcessingPlan(
        processing_plan_id=plan_id or uuid4(),
        processing_plan_version=1,
        schema_version=SCHEMA_VERSION,
        tenant_id=tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        asset_type=asset_type,
        trust_state=trust_state,
        catalog_ref=None,
        created_at=created_at,
        correlation_id=correlation_id,
        plan_fingerprint=fingerprint_projection(body).value,
        status=ProcessingPlanStatus.DRAFT,
        source_id=source_id,
        source_type=source_type,
        raw_reference=raw_reference,
        recommended_processors=processors,
        pii_summary=tuple(pii_summary),
        quality_gates=tuple(dict(gate) for gate in quality_gates),
    )
