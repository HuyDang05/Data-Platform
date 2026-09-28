"""Map Layer 1 public ProcessingPlanView into a Layer 2 owned document."""

from __future__ import annotations

from data_platform.layer1.contracts.v7.processing_plan import ProcessingPlanView
from data_platform.layer2.application.ports.processing_plan_reader import (
    CatalogRefDocument,
    ProcessingPlanDocument,
)


def plan_document_from_view(view: ProcessingPlanView) -> ProcessingPlanDocument:
    return ProcessingPlanDocument(
        processing_plan_id=view.processing_plan_id,
        processing_plan_version=view.processing_plan_version,
        schema_version=view.schema_version,
        tenant_id=view.tenant_id,
        asset_id=view.asset_id,
        asset_version=view.asset_version,
        asset_type=view.asset_type,
        trust_state=str(view.trust_state),
        catalog_ref=CatalogRefDocument(
            external_id=view.catalog_ref.external_id,
            catalog_fqn=view.catalog_ref.catalog_fqn,
            catalog_kind=view.catalog_ref.catalog_kind,
            external_version=view.catalog_ref.external_version,
            etag=view.catalog_ref.etag,
        ),
        created_at=view.created_at,
        correlation_id=view.correlation_id,
        plan_fingerprint=view.plan_fingerprint,
        status=str(view.status),
        source_id=view.source_id,
        source_type=view.source_type,
        raw_reference=view.raw_reference,
        recommended_processors=tuple(view.recommended_processors),
        pii_summary=tuple(view.pii_summary),
        quality_gates=tuple(
            {"gate": item.gate, "expectation": item.expectation} for item in view.quality_gates
        ),
    )
