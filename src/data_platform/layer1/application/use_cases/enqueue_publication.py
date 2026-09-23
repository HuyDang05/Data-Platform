"""Enqueue a catalog publication without calling the external catalog."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.catalog_publish_publisher import CatalogPublishPublisher
from data_platform.layer1.contracts.errors import (
    ConflictError,
    Layer1V7ErrorCode,
    PublicationContractError,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.domain.catalog_projection import (
    DesiredCatalogProjection,
    build_projection,
    catalog_fqn,
    map_sql_catalog_body,
    mapping_key_for_asset_type,
    p1_catalog_mapping_supported,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata
from data_platform.layer1.domain.publication import Publication, create_publication
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    glossary_terms_approved,
    restricted_sensitivity,
    trust_state_from_annotations,
    unresolved_security_conflict,
)
from data_platform.shared.contracts.access import AccessContext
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


class _PublisherDirectory(Protocol):
    def can_publish(self, actor_id: str, tenant_id: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class EnqueuePublicationResult:
    publication: Publication
    created: bool
    dispatch_confirmed: bool


def _annotation_values(
    annotations: Sequence[Mapping[str, object]], kinds: set[str]
) -> tuple[str, ...]:
    values: list[str] = []
    for item in annotations:
        kind = str(item.get("annotation_type") or item.get("claim_type") or "").upper()
        if kind not in kinds:
            continue
        raw = item.get("verified_value") or item.get("controlled_ref") or item.get("term_id")
        if raw:
            values.append(str(raw))
    return tuple(values)


def _assert_idempotent_replay(
    existing: Publication,
    *,
    asset_id: UUID,
    asset_version: int,
    expected_catalog_version: int | None,
) -> None:
    same_asset = existing.asset_id == asset_id
    same_version = existing.asset_version == asset_version
    same_desired = (
        expected_catalog_version is None
        or existing.desired_catalog_version == expected_catalog_version
    )
    if same_asset and same_version and same_desired:
        return
    raise PublicationContractError(
        Layer1V7ErrorCode.PUBLICATION_VERSION_CONFLICT,
        "Idempotency key was used for a different publication request",
    )


class EnqueuePublication:
    def __init__(
        self,
        repository: CatalogRepository,
        mapping: _CatalogMapping,
        policy: _PublicationPolicy,
        publishers: _PublisherDirectory,
        publisher: CatalogPublishPublisher,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._mapping = mapping
        self._policy = policy
        self._publishers = publishers
        self._publisher = publisher
        self._clock = clock

    def execute(
        self,
        asset_id: UUID,
        *,
        asset_version: int,
        expected_catalog_version: int | None,
        idempotency_key: str,
        context: AccessContext,
    ) -> EnqueuePublicationResult:
        if not self._publishers.can_publish(context.actor_id, context.tenant_id):
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_PERMISSION_ERROR,
                "Actor is not permitted to publish catalog metadata",
            )
        now = self._clock.now()
        created = False
        try:
            with self._repository.transaction() as unit:
                existing = unit.find_publication_by_idempotency(context.tenant_id, idempotency_key)
                if existing is not None:
                    _assert_idempotent_replay(
                        existing,
                        asset_id=asset_id,
                        asset_version=asset_version,
                        expected_catalog_version=expected_catalog_version,
                    )
                    publication = existing
                else:
                    publication = self._create(
                        unit,
                        asset_id=asset_id,
                        asset_version=asset_version,
                        expected_catalog_version=expected_catalog_version,
                        idempotency_key=idempotency_key,
                        context=context,
                    )
                    created = True
        except ConflictError:
            with self._repository.transaction() as unit:
                raced = unit.find_publication_by_idempotency(context.tenant_id, idempotency_key)
            if raced is None:
                raise
            _assert_idempotent_replay(
                raced,
                asset_id=asset_id,
                asset_version=asset_version,
                expected_catalog_version=expected_catalog_version,
            )
            publication = raced
            created = False
        if not created:
            return EnqueuePublicationResult(publication, created=False, dispatch_confirmed=True)
        message = CatalogPublicationTaskV7(
            publication_id=publication.id,
            tenant_id=publication.tenant_id,
            asset_id=publication.asset_id,
            asset_version=publication.asset_version,
            environment_id=context.environment_id,
            correlation_id=publication.correlation_id,
            idempotency_key=publication.idempotency_key,
            published_at=now,
        )
        outcome = self._publisher.publish(message)
        return EnqueuePublicationResult(
            publication,
            created=True,
            dispatch_confirmed=outcome.confirmed,
        )

    def _create(
        self,
        unit: object,
        *,
        asset_id: UUID,
        asset_version: int,
        expected_catalog_version: int | None,
        idempotency_key: str,
        context: AccessContext,
    ) -> Publication:
        asset = unit.get_asset(context.tenant_id, asset_id)  # type: ignore[attr-defined]
        version = unit.load_asset_version_number(  # type: ignore[attr-defined]
            context.tenant_id, asset_id, asset_version
        )
        if asset is None:
            raise ResourceNotFoundError("Asset not found")
        if version is None:
            raise PublicationContractError(
                Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                "Asset version was not found",
            )
        annotations = unit.list_verified_annotations(  # type: ignore[attr-defined]
            context.tenant_id, asset_id, asset_version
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
            stored = unit.get_catalog_reference_by_fqn(  # type: ignore[attr-defined]
                context.tenant_id,
                catalog_fqn(
                    tenant_id=context.tenant_id,
                    source_id=asset.source_id,
                    schema_name=identity.schema_name,
                    object_name=identity.object_name,
                ),
            )
        assert_publication_eligible(
            PublicationEligibilityInput(
                caller_tenant_id=context.tenant_id,
                asset_tenant_id=asset.tenant_id,
                asset_version=asset_version,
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
            owner=next(iter(_annotation_values(annotations, {"OWNER"})), None),
            domain=next(iter(_annotation_values(annotations, {"DOMAIN"})), None),
            glossary_terms=_annotation_values(annotations, {"GLOSSARY", "GLOSSARY_TERM"}),
            tags=_annotation_values(annotations, {"TAG", "PII"}),
            trust_state=trust_state_from_annotations(annotations),
        )
        projection = build_projection(
            tenant_id=asset.tenant_id,
            asset_id=asset.id,
            asset_version=asset_version,
            source_id=asset.source_id,
            schema_name=identity.schema_name,
            object_name=identity.object_name,
            asset_type=mapping_type,
            mapping_version=self._mapping.mapping_version(),
            body=body,
            desired_catalog_version=expected_catalog_version or 1,
        )
        publication = create_publication(
            tenant_id=asset.tenant_id,
            asset_id=asset.id,
            asset_version=asset_version,
            mapping_version=projection.mapping_version,
            projection_fingerprint=projection.fingerprint.value,
            correlation_id=context.correlation_id,
            idempotency_key=idempotency_key,
            actor_id=context.actor_id,
            created_at=self._clock.now(),
            desired_catalog_version=projection.desired_catalog_version,
            expected_asset_version=asset_version,
        )
        unit.insert_pending_publication(publication)  # type: ignore[attr-defined]
        unit.persist_catalog_projection(publication_id=publication.id, projection=projection)  # type: ignore[attr-defined]
        return publication


def build_sql_projection_for_asset(
    *,
    tenant_id: str,
    asset_id: UUID,
    asset_version: int,
    source_id: UUID,
    metadata: CanonicalMetadata,
    display_name: str,
    mapping_version: str,
    annotations: Sequence[Mapping[str, object]],
) -> DesiredCatalogProjection:
    identity = metadata.identity
    body = map_sql_catalog_body(
        metadata=metadata,
        display_name=display_name,
        owner=next(iter(_annotation_values(annotations, {"OWNER"})), None),
        domain=next(iter(_annotation_values(annotations, {"DOMAIN"})), None),
        glossary_terms=_annotation_values(annotations, {"GLOSSARY", "GLOSSARY_TERM"}),
        tags=_annotation_values(annotations, {"TAG", "PII"}),
        trust_state=trust_state_from_annotations(annotations),
    )
    return build_projection(
        tenant_id=tenant_id,
        asset_id=asset_id,
        asset_version=asset_version,
        source_id=source_id,
        schema_name=identity.schema_name,
        object_name=identity.object_name,
        asset_type=mapping_key_for_asset_type(metadata.asset_type.value),
        mapping_version=mapping_version,
        body=body,
    )
