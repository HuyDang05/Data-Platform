"""Logical source aggregate and immutable configuration version lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    SourceConfiguration,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    SOURCE_KIND_BY_TYPE,
    ConfigLifecycle,
    SourceKind,
    SourceLifecycle,
    SourceType,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OrganizationId,
    OwnerId,
    SourceId,
    SourceKey,
    strong_etag,
)


@dataclass(frozen=True, slots=True)
class SourceConfigVersion:
    config_version_id: UUID
    source_id: SourceId
    organization_id: OrganizationId
    version_no: int
    status: ConfigLifecycle
    configuration: SourceConfiguration
    canonical_hash: str
    change_summary: str
    created_by: str
    created_at: datetime
    validated_at: datetime | None = None
    published_at: datetime | None = None
    superseded_at: datetime | None = None
    rejected_at: datetime | None = None
    validation_fact_id: UUID | None = None
    discovery_fact_id: UUID | None = None

    def __post_init__(self) -> None:
        if self.version_no < 1:
            raise ValueError("version_no must be positive")
        if not 1 <= len(self.change_summary.strip()) <= 500:
            raise ValueError("change_summary must be 1-500 characters")

    def validate(
        self, *, validation_fact_id: UUID, discovery_fact_id: UUID, occurred_at: datetime
    ) -> SourceConfigVersion:
        if self.status is not ConfigLifecycle.DRAFT:
            raise SourceRegistryError("L1-INVALID-TRANSITION", "only DRAFT can become VALIDATED")
        return replace(
            self,
            status=ConfigLifecycle.VALIDATED,
            validated_at=occurred_at,
            validation_fact_id=validation_fact_id,
            discovery_fact_id=discovery_fact_id,
        )

    def publish(self, occurred_at: datetime) -> SourceConfigVersion:
        if self.status is not ConfigLifecycle.VALIDATED:
            raise SourceRegistryError(
                "L1-PUBLISH-PRECONDITION-FAILED",
                "target config must be VALIDATED",
                failed_gates=("CONFIG_NOT_VALIDATED",),
            )
        return replace(self, status=ConfigLifecycle.PUBLISHED, published_at=occurred_at)

    def supersede(self, occurred_at: datetime) -> SourceConfigVersion:
        if self.status is not ConfigLifecycle.PUBLISHED:
            raise SourceRegistryError("L1-INVALID-TRANSITION", "only PUBLISHED can be superseded")
        return replace(self, status=ConfigLifecycle.SUPERSEDED, superseded_at=occurred_at)

    def reject(self, occurred_at: datetime) -> SourceConfigVersion:
        if self.status not in {ConfigLifecycle.DRAFT, ConfigLifecycle.VALIDATED}:
            raise SourceRegistryError("L1-INVALID-TRANSITION", "config cannot be rejected")
        return replace(self, status=ConfigLifecycle.REJECTED, rejected_at=occurred_at)


@dataclass(slots=True)
class LogicalSource:
    source_id: SourceId
    organization_id: OrganizationId
    source_key: SourceKey
    display_name: DisplayName
    source_type: SourceType
    technical_owner_id: OwnerId
    business_owner_id: OwnerId | None
    lifecycle: SourceLifecycle
    row_version: int
    created_at: datetime
    updated_at: datetime
    published_config_version_id: UUID | None = None
    disabled_at: datetime | None = None
    archived_at: datetime | None = None
    versions: dict[int, SourceConfigVersion] = field(default_factory=dict)

    @property
    def source_kind(self) -> SourceKind:
        return SOURCE_KIND_BY_TYPE[self.source_type]

    @property
    def etag(self) -> str:
        return strong_etag(self.source_id, self.row_version)

    def _mutable(self) -> None:
        if self.lifecycle is SourceLifecycle.ARCHIVED:
            raise SourceRegistryError("L1-SOURCE-ARCHIVED", "archived sources cannot be mutated")

    def require_etag(self, supplied: str) -> None:
        if supplied != self.etag:
            raise SourceRegistryError(
                "L1-VERSION-CONFLICT",
                "source version changed",
                status=412,
                retryable=True,
                current_etag=self.etag,
            )

    def add_config(self, config: SourceConfigVersion, occurred_at: datetime) -> None:
        self._mutable()
        expected = max(self.versions, default=0) + 1
        if config.source_id != self.source_id or config.organization_id != self.organization_id:
            raise ValueError("config does not belong to source")
        if config.version_no != expected or config.status is not ConfigLifecycle.DRAFT:
            raise SourceRegistryError("L1-INVALID-CONFIG-VERSION", "config sequence is invalid")
        if config.configuration.source_type is not self.source_type:
            raise SourceRegistryError("L1-INVALID-CONFIG-VERSION", "source_type cannot change")
        self.versions[config.version_no] = config
        self._touch(occurred_at)

    def update_metadata(
        self,
        *,
        display_name: DisplayName | None,
        technical_owner_id: OwnerId | None,
        business_owner_id: OwnerId | None,
        change_business_owner: bool,
        occurred_at: datetime,
    ) -> None:
        self._mutable()
        if display_name is not None:
            self.display_name = display_name
        if technical_owner_id is not None:
            self.technical_owner_id = technical_owner_id
        if change_business_owner:
            self.business_owner_id = business_owner_id
        self._touch(occurred_at)

    def publish(self, version_no: int, occurred_at: datetime) -> None:
        self._mutable()
        target = self.versions.get(version_no)
        if target is None:
            raise SourceRegistryError(
                "L1-CONFIG-NOT-FOUND", "config version was not found", status=404
            )
        if self.business_owner_id is None:
            raise SourceRegistryError(
                "L1-PUBLISH-PRECONDITION-FAILED",
                "publication requires a business owner",
                failed_gates=("BUSINESS_OWNER_REQUIRED",),
            )
        if self.published_config_version_id is not None:
            current_no = next(
                number
                for number, config in self.versions.items()
                if config.config_version_id == self.published_config_version_id
            )
            if current_no != version_no:
                self.versions[current_no] = self.versions[current_no].supersede(occurred_at)
        self.versions[version_no] = target.publish(occurred_at)
        self.published_config_version_id = target.config_version_id
        self.lifecycle = SourceLifecycle.ACTIVE
        self.disabled_at = None
        self._touch(occurred_at)

    def reactivate(self, occurred_at: datetime) -> None:
        self._mutable()
        if (
            self.lifecycle is not SourceLifecycle.DISABLED
            or self.published_config_version_id is None
        ):
            raise SourceRegistryError("L1-INVALID-TRANSITION", "source cannot be reactivated")
        self.lifecycle = SourceLifecycle.ACTIVE
        self.disabled_at = None
        self._touch(occurred_at)

    def disable(self, reason: str, occurred_at: datetime) -> str:
        self._mutable()
        normalized = reason.strip()
        if self.lifecycle is not SourceLifecycle.ACTIVE:
            raise SourceRegistryError("L1-INVALID-TRANSITION", "only ACTIVE can be disabled")
        if not 10 <= len(normalized) <= 500:
            raise SourceRegistryError(
                "L1-INVALID-DISABLE-REASON",
                "disable reason must be 10-500 characters",
                status=422,
                field_path="reason",
            )
        self.lifecycle = SourceLifecycle.DISABLED
        self.disabled_at = occurred_at
        self._touch(occurred_at)
        return normalized

    def archive(self, occurred_at: datetime) -> None:
        self._mutable()
        if self.lifecycle not in {SourceLifecycle.DRAFT, SourceLifecycle.DISABLED}:
            raise SourceRegistryError("L1-INVALID-TRANSITION", "source cannot be archived")
        self.lifecycle = SourceLifecycle.ARCHIVED
        self.archived_at = occurred_at
        self._touch(occurred_at)

    def _touch(self, occurred_at: datetime) -> None:
        self.row_version += 1
        self.updated_at = occurred_at
