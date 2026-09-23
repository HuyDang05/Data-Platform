"""Execute catalog upsert for a pending publication."""

from __future__ import annotations

from dataclasses import replace
from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.external_catalog import CatalogEntity, ExternalCatalog
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_projection import (
    build_projection,
    map_sql_catalog_body,
    mapping_key_for_asset_type,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata
from data_platform.layer1.domain.publication import Publication, PublicationAttempt
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    glossary_terms_approved,
    trust_state_from_annotations,
    unresolved_security_conflict,
)
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.shared.kernel.clock import Clock


class _PublicationPolicy(Protocol):
    allow_verified: bool
    allow_provisional: bool
    require_approved_glossary: bool


class _CatalogMapping(Protocol):
    def is_supported(self, asset_type: str) -> bool: ...

    def mapping_version(self) -> str: ...

    def catalog_kind(self, asset_type: str) -> str: ...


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
                    mapping_supported=self._mapping.is_supported(mapping_type),
                    allow_verified=self._policy.allow_verified,
                    allow_provisional=self._policy.allow_provisional,
                )
            )
            metadata = version.canonical_metadata
            if not isinstance(metadata, CanonicalMetadata):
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
            identity = metadata.identity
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
            entity = self._upsert(tenant_id, mapping_type, projection, publishing.etag)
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
            return succeeded

    def _upsert(
        self,
        tenant_id: str,
        mapping_type: str,
        projection: object,
        etag: str | None,
    ) -> CatalogEntity:
        return self._catalog.upsert(
            tenant_id=tenant_id,
            catalog_fqn=projection.catalog_fqn,  # type: ignore[attr-defined]
            catalog_kind=self._mapping.catalog_kind(mapping_type),
            body=dict(projection.body),  # type: ignore[attr-defined]
            etag=etag,
        )
