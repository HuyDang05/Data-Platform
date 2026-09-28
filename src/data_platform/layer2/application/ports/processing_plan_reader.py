"""Read ProcessingPlan through a Layer 2 owned document."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID


@dataclass(frozen=True, slots=True)
class CatalogRefDocument:
    external_id: str
    catalog_fqn: str
    catalog_kind: str
    external_version: str | None
    etag: str | None


@dataclass(frozen=True, slots=True)
class ProcessingPlanDocument:
    processing_plan_id: UUID
    processing_plan_version: int
    schema_version: str
    tenant_id: str
    asset_id: UUID
    asset_version: int
    asset_type: str
    trust_state: str
    catalog_ref: CatalogRefDocument
    created_at: datetime
    correlation_id: UUID
    plan_fingerprint: str
    status: str
    source_id: UUID
    source_type: str
    raw_reference: str
    recommended_processors: tuple[str, ...]
    pii_summary: tuple[str, ...]
    quality_gates: tuple[Mapping[str, str], ...]


class ProcessingPlanReader(Protocol):
    def read(
        self,
        tenant_id: str,
        plan_id: UUID,
        *,
        version: int,
    ) -> ProcessingPlanDocument | None: ...
