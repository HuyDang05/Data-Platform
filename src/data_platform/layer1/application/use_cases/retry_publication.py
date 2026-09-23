"""Manual retry of RETRYING/FAILED catalog publication. Attempt history is kept."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.catalog_publish_publisher import CatalogPublishPublisher
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublicationResult
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7
from data_platform.layer1.domain.catalog_projection import (
    catalog_fqn,
    mapping_key_for_asset_type,
    p1_catalog_mapping_supported,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    glossary_terms_approved,
    restricted_sensitivity,
    trust_state_from_annotations,
    unresolved_security_conflict,
)
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock

_RETRYABLE_STATUSES = frozenset({PublicationStatus.RETRYING, PublicationStatus.FAILED})


class _PublicationPolicy(Protocol):
    @property
    def allow_verified(self) -> bool: ...

    @property
    def allow_provisional(self) -> bool: ...

    @property
    def require_approved_glossary(self) -> bool: ...


class _CatalogMapping(Protocol):
    def is_supported(self, asset_type: str) -> bool: ...


class _PublisherDirectory(Protocol):
    def can_publish(self, actor_id: str, tenant_id: str) -> bool: ...

    def can_retry_failed(self, actor_id: str, tenant_id: str) -> bool: ...


class RetryPublication:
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
        publication_id: UUID,
        *,
        idempotency_key: str,
        context: AccessContext,
    ) -> EnqueuePublicationResult:
        del idempotency_key
        if not self._publishers.can_publish(context.actor_id, context.tenant_id):
            raise PublicationContractError(
                Layer1V7ErrorCode.CATALOG_PERMISSION_ERROR,
                "Actor is not permitted to publish catalog metadata",
            )
        now = self._clock.now()
        with self._repository.transaction() as unit:
            publication = unit.get_publication(context.tenant_id, publication_id)
            if publication is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Publication was not found",
                )
            if publication.status not in _RETRYABLE_STATUSES:
                raise PublicationContractError(
                    Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE,
                    "Only RETRYING or FAILED publications can be retried",
                )
            if publication.status is PublicationStatus.FAILED and not (
                self._publishers.can_retry_failed(context.actor_id, context.tenant_id)
            ):
                raise PublicationContractError(
                    Layer1V7ErrorCode.CATALOG_PERMISSION_ERROR,
                    "Actor is not permitted to retry a failed publication",
                )
            siblings = unit.list_publications_for_asset(
                context.tenant_id,
                publication.asset_id,
                asset_version=publication.asset_version,
            )
            if any(
                item.status is PublicationStatus.SUCCEEDED
                and item.desired_catalog_version == publication.desired_catalog_version
                and item.id != publication.id
                for item in siblings
            ):
                raise PublicationContractError(
                    Layer1V7ErrorCode.PUBLICATION_VERSION_CONFLICT,
                    "A succeeded publication already exists for this desired version",
                )
            asset = unit.get_asset(context.tenant_id, publication.asset_id)
            version = unit.load_asset_version_number(
                context.tenant_id, publication.asset_id, publication.asset_version
            )
            if asset is None or version is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Asset version was not found",
                )
            annotations = unit.list_verified_annotations(
                context.tenant_id, publication.asset_id, publication.asset_version
            )
            mapping_type = mapping_key_for_asset_type(asset.asset_type.value)
            mapping_supported = self._mapping.is_supported(
                mapping_type
            ) and p1_catalog_mapping_supported(mapping_type)
            metadata = version.canonical_metadata
            stored = None
            if mapping_supported and isinstance(metadata, CanonicalMetadata):
                stored = unit.get_catalog_reference_by_fqn(
                    context.tenant_id,
                    catalog_fqn(
                        tenant_id=context.tenant_id,
                        source_id=asset.source_id,
                        schema_name=metadata.identity.schema_name,
                        object_name=metadata.identity.object_name,
                    ),
                )
            assert_publication_eligible(
                PublicationEligibilityInput(
                    caller_tenant_id=context.tenant_id,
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
            created=False,
            dispatch_confirmed=outcome.confirmed,
        )
