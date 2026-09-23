"""Execute catalog upsert for a pending publication."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.external_catalog import CatalogEntity, ExternalCatalog
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_errors import (
    field_diff_names,
    publication_status_for_catalog_error,
)
from data_platform.layer1.domain.catalog_projection import (
    build_projection,
    catalog_fqn,
    map_sql_catalog_body,
    mapping_key_for_asset_type,
    p1_catalog_mapping_supported,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata
from data_platform.layer1.domain.processing_plan import create_processing_plan
from data_platform.layer1.domain.publication import Publication, PublicationAttempt
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    glossary_terms_approved,
    restricted_sensitivity,
    trust_state_from_annotations,
    unresolved_security_conflict,
)
from data_platform.layer1.domain.publication_events import (
    asset_published_event,
    catalog_publication_succeeded_event,
)
from data_platform.layer1.domain.publication_states import (
    CatalogTrustState,
    ProcessingPlanStatus,
    PublicationStatus,
)
from data_platform.shared.kernel.clock import Clock


class _PublicationPolicy(Protocol):
    @property
    def allow_verified(self) -> bool: ...

    @property
    def allow_provisional(self) -> bool: ...

    @property
    def require_approved_glossary(self) -> bool: ...


class _CatalogMapping(Protocol):
    def is_supported(self, asset_type: str) -> bool: ...

    def mapping_version(self) -> str: ...

    def catalog_kind(self, asset_type: str) -> str: ...

    def recommended_processors(self, asset_type: str) -> tuple[str, ...]: ...


class ExecutePublication:
    def __init__(
        self,
        repository: CatalogRepository,
        catalog: ExternalCatalog,
        mapping: _CatalogMapping,
        policy: _PublicationPolicy,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._catalog = catalog
        self._mapping = mapping
        self._policy = policy
        self._clock = clock

    def execute(self, tenant_id: str, publication_id: UUID) -> Publication:
        now = self._clock.now()
        with self._repository.transaction() as unit:
            publication = unit.get_publication(tenant_id, publication_id)
            if publication is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Publication was not found",
                )
            if publication.status is PublicationStatus.SUCCEEDED:
                return publication
            asset = unit.get_asset(tenant_id, publication.asset_id)
            version = unit.load_asset_version_number(
                tenant_id, publication.asset_id, publication.asset_version
            )
            if asset is None or version is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Asset version was not found",
                )
            annotations = unit.list_verified_annotations(
                tenant_id, publication.asset_id, publication.asset_version
            )
            mapping_type = mapping_key_for_asset_type(asset.asset_type.value)
            mapping_supported = self._mapping.is_supported(
                mapping_type
            ) and p1_catalog_mapping_supported(mapping_type)
            metadata = version.canonical_metadata
            stored = None
            identity = None
            if mapping_supported and isinstance(metadata, CanonicalMetadata):
                identity = metadata.identity
                stored = unit.get_catalog_reference_by_fqn(
                    tenant_id,
                    catalog_fqn(
                        tenant_id=tenant_id,
                        source_id=asset.source_id,
                        schema_name=identity.schema_name,
                        object_name=identity.object_name,
                    ),
                )
            assert_publication_eligible(
                PublicationEligibilityInput(
                    caller_tenant_id=tenant_id,
                    asset_tenant_id=asset.tenant_id,
                    asset_version=publication.asset_version,
                    asset_exists=True,
                    trust_state=trust_state_from_annotations(annotations),
                    lifecycle=asset.observation_status.value,
                    glossary_approved=glossary_terms_approved(
                        annotations, required=self._policy.require_approved_glossary
                    ),
                    unresolved_security_conflict=unresolved_security_conflict(annotations),
                    asset_type=mapping_type,
                    mapping_supported=mapping_supported,
                    allow_verified=self._policy.allow_verified,
                    allow_provisional=self._policy.allow_provisional,
                    existing_catalog_entity=stored is not None,
                    restricted=restricted_sensitivity(annotations),
                )
            )
            if not isinstance(metadata, CanonicalMetadata) or identity is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.CATALOG_MAPPING_UNSUPPORTED,
                    "Asset type has no supported catalog mapping",
                )
            body = map_sql_catalog_body(
                metadata=metadata,
                display_name=asset.display_name,
                owner=next(
                    (
                        str(item.get("verified_value"))
                        for item in annotations
                        if str(item.get("annotation_type") or "").upper() == "OWNER"
                        and item.get("verified_value")
                    ),
                    None,
                ),
                domain=next(
                    (
                        str(item.get("verified_value"))
                        for item in annotations
                        if str(item.get("annotation_type") or "").upper() == "DOMAIN"
                        and item.get("verified_value")
                    ),
                    None,
                ),
                glossary_terms=tuple(
                    str(item.get("verified_value") or item.get("controlled_ref"))
                    for item in annotations
                    if str(item.get("annotation_type") or "").upper()
                    in {"GLOSSARY", "GLOSSARY_TERM"}
                    and (item.get("verified_value") or item.get("controlled_ref"))
                ),
                tags=tuple(
                    str(item.get("verified_value"))
                    for item in annotations
                    if str(item.get("annotation_type") or "").upper() in {"TAG", "PII"}
                    and item.get("verified_value")
                ),
                trust_state=trust_state_from_annotations(annotations),
            )
            projection = build_projection(
                tenant_id=tenant_id,
                asset_id=asset.id,
                asset_version=publication.asset_version,
                source_id=asset.source_id,
                schema_name=identity.schema_name,
                object_name=identity.object_name,
                asset_type=mapping_type,
                mapping_version=self._mapping.mapping_version(),
                body=body,
                desired_catalog_version=publication.desired_catalog_version,
            )
            publishing = publication.transition(PublicationStatus.PUBLISHING, now=now)
            unit.persist_publication(publishing)
            if_match = publishing.etag
            if if_match is None and stored is not None:
                raw_etag = stored.get("etag")
                if_match = str(raw_etag) if raw_etag else None
            try:
                entity = self._upsert(tenant_id, mapping_type, projection, if_match)
            except PublicationContractError as error:
                status = publication_status_for_catalog_error(error)
                failed = replace(
                    publishing.transition(status, now=now),
                    error_code=str(error.code),
                )
                unit.persist_publication(failed)
                unit.append_publication_attempt(
                    tenant_id,
                    failed.id,
                    PublicationAttempt(
                        attempt_number=failed.attempt_count,
                        started_at=now,
                        finished_at=now,
                        result=status.value,
                        error_code=str(error.code),
                        retryable=status is PublicationStatus.RETRYING,
                    ),
                )
                if status is PublicationStatus.CONFLICT:
                    seen = self._catalog.get_by_fqn(tenant_id, projection.catalog_fqn)
                    unit.persist_reconciliation_report(
                        tenant_id=tenant_id,
                        publication_id=failed.id,
                        result="ETAG_CONFLICT",
                        internal_version=failed.desired_catalog_version,
                        external_version=None if seen is None else seen.external_version,
                        etag_stored=if_match,
                        etag_seen=None if seen is None else seen.etag,
                        field_diff={
                            "fields": list(
                                field_diff_names(
                                    dict(projection.body),
                                    {} if seen is None else seen.body,
                                )
                            )
                        },
                        created_at=now,
                    )
                return failed
            succeeded = replace(
                publishing.transition(PublicationStatus.SUCCEEDED, now=now),
                catalog_ref=entity.catalog_fqn,
                external_id=entity.external_id,
                external_version=entity.external_version,
                etag=entity.etag,
                error_code=None,
            )
            unit.persist_publication(succeeded)
            unit.persist_catalog_reference(
                tenant_id=tenant_id,
                publication_id=succeeded.id,
                external_id=entity.external_id,
                catalog_kind=entity.catalog_kind,
                catalog_fqn=entity.catalog_fqn,
                external_version=entity.external_version,
                etag=entity.etag,
                published_at=now,
            )
            unit.append_publication_attempt(
                tenant_id,
                succeeded.id,
                PublicationAttempt(
                    attempt_number=succeeded.attempt_count,
                    started_at=now,
                    finished_at=now,
                    result=PublicationStatus.SUCCEEDED.value,
                    error_code=None,
                    retryable=False,
                ),
            )
            pii = tuple(
                str(item.get("verified_value"))
                for item in annotations
                if str(item.get("annotation_type") or "").upper() == "PII"
                and item.get("verified_value")
            )
            quality_gates = tuple(
                {
                    "gate": str(item.get("verified_value") or "completeness"),
                    "expectation": str(item.get("expectation") or "required"),
                }
                for item in annotations
                if str(item.get("annotation_type") or "").upper() == "QUALITY_GATE"
            )
            ready_plan = None
            trust = CatalogTrustState(trust_state_from_annotations(annotations))
            try:
                draft = create_processing_plan(
                    tenant_id=tenant_id,
                    asset_id=asset.id,
                    asset_version=publication.asset_version,
                    asset_type=mapping_type,
                    trust_state=trust,
                    source_id=asset.source_id,
                    source_type="POSTGRESQL",
                    raw_reference=(
                        f"{identity.database_name}.{identity.schema_name}.{identity.object_name}"
                    ),
                    recommended_processors=self._mapping.recommended_processors(mapping_type),
                    correlation_id=publication.correlation_id,
                    created_at=now,
                    pii_summary=pii,
                    quality_gates=quality_gates,
                )
                catalogued = draft.mark_ready(
                    {
                        "external_id": entity.external_id,
                        "catalog_fqn": entity.catalog_fqn,
                        "catalog_kind": entity.catalog_kind,
                        "external_version": entity.external_version,
                        "etag": entity.etag,
                    }
                )
                if trust is CatalogTrustState.STALE:
                    ready_plan = catalogued.mark_stale()
                else:
                    ready_plan = catalogued
            except PublicationContractError:
                ready_plan = None
            for existing_plan in unit.list_processing_plans_for_asset(tenant_id, asset.id):
                if existing_plan.status is not ProcessingPlanStatus.READY:
                    continue
                retired = (
                    existing_plan.mark_stale()
                    if trust is CatalogTrustState.STALE
                    else existing_plan.supersede()
                )
                unit.persist_processing_plan(retired, publication_id=succeeded.id)
            if ready_plan is not None:
                unit.persist_processing_plan(ready_plan, publication_id=succeeded.id)
                succeeded = replace(
                    succeeded,
                    processing_plan_id=ready_plan.processing_plan_id,
                    processing_plan_version=ready_plan.processing_plan_version,
                )
                unit.persist_publication(succeeded)
            unit.append_publication_outbox(
                event_type="catalog.publication_succeeded",
                tenant_id=tenant_id,
                publication_id=succeeded.id,
                payload=catalog_publication_succeeded_event(
                    tenant_id=tenant_id,
                    publication_id=succeeded.id,
                    asset_id=asset.id,
                    asset_version=succeeded.asset_version,
                    external_id=entity.external_id,
                    catalog_ref=entity.catalog_fqn,
                    desired_version=succeeded.desired_catalog_version,
                    external_version=entity.external_version,
                    correlation_id=succeeded.correlation_id,
                    occurred_at=now,
                ),
                correlation_id=succeeded.correlation_id,
                occurred_at=now,
            )
            if ready_plan is not None and ready_plan.status is ProcessingPlanStatus.READY:
                unit.append_publication_outbox(
                    event_type="layer1.asset.published",
                    tenant_id=tenant_id,
                    publication_id=succeeded.id,
                    payload=asset_published_event(
                        tenant_id=tenant_id,
                        asset_id=asset.id,
                        asset_version=succeeded.asset_version,
                        trust_state=ready_plan.trust_state.value,
                        catalog_ref=entity.catalog_fqn,
                        processing_plan_id=ready_plan.processing_plan_id,
                        processing_plan_version=ready_plan.processing_plan_version,
                        correlation_id=succeeded.correlation_id,
                        occurred_at=now,
                    ),
                    correlation_id=succeeded.correlation_id,
                    occurred_at=now,
                )
            return succeeded

    def _upsert(
        self,
        tenant_id: str,
        mapping_type: str,
        projection: object,
        etag: str | None,
    ) -> CatalogEntity:
        catalog_fqn = projection.catalog_fqn  # type: ignore[attr-defined]
        desired_body = dict(projection.body)  # type: ignore[attr-defined]
        try:
            return self._catalog.upsert(
                tenant_id=tenant_id,
                catalog_fqn=catalog_fqn,
                catalog_kind=self._mapping.catalog_kind(mapping_type),
                body=desired_body,
                etag=etag,
            )
        except PublicationContractError as error:
            if str(error.code) != Layer1V7ErrorCode.CATALOG_WRITE_AMBIGUOUS.value:
                raise
            seen = self._catalog.get_by_fqn(tenant_id, catalog_fqn)
            if seen is None:
                return self._catalog.upsert(
                    tenant_id=tenant_id,
                    catalog_fqn=catalog_fqn,
                    catalog_kind=self._mapping.catalog_kind(mapping_type),
                    body=desired_body,
                    etag=None,
                )
            if field_diff_names(desired_body, seen.body):
                raise PublicationContractError(
                    Layer1V7ErrorCode.CATALOG_ETAG_CONFLICT,
                    "Catalog entity was modified externally",
                ) from error
            return seen
