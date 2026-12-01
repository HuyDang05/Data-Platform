"""Sanitized external fact ports consumed by M01."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.configuration import AdapterPin
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    CredentialType,
    SourceType,
)


class AdapterDescriptorStatus(StrEnum):
    ENABLED = "ENABLED"
    DEPRECATED = "DEPRECATED"
    DISABLED = "DISABLED"


@dataclass(frozen=True, slots=True)
class OwnerFact:
    owner_id: str
    organization_id: str
    active: bool


@dataclass(frozen=True, slots=True)
class CredentialFact:
    reference_id: UUID
    organization_id: str
    credential_type: CredentialType
    revision: str
    active: bool


@dataclass(frozen=True, slots=True)
class AdapterDescriptorFact:
    source_type: SourceType
    key: str
    version: str
    checksum: str
    status: AdapterDescriptorStatus
    capabilities: frozenset[str]

    @property
    def enabled(self) -> bool:
        return self.status is AdapterDescriptorStatus.ENABLED


@dataclass(frozen=True, slots=True)
class ConnectorActionDecisionFact:
    connector_key: str | None
    action: str
    allowed: bool
    code: str
    reason: str
    allowed_actions: frozenset[str]


@dataclass(frozen=True, slots=True)
class PublishFact:
    source_id: UUID
    config_version_id: UUID
    validation_fact_id: UUID
    discovery_fact_id: UUID
    validation_succeeded: bool
    discovery_succeeded: bool
    candidate_observed_at: datetime


class OwnerDirectory(Protocol):
    def get_owner(self, owner_id: str) -> OwnerFact | None: ...


class CredentialDirectory(Protocol):
    def get_credential(self, reference_id: UUID) -> CredentialFact | None: ...


class AdapterDescriptorReader(Protocol):
    def select_for_new_config(
        self, source_type: SourceType, required_major: int
    ) -> AdapterDescriptorFact | None: ...

    def get_exact(
        self, source_type: SourceType, adapter_pin: AdapterPin
    ) -> AdapterDescriptorFact | None: ...

    def evaluate_connector_action(
        self, source_type: SourceType, action: str
    ) -> ConnectorActionDecisionFact: ...


class PublishFactReader(Protocol):
    def get_publish_fact(self, source_id: UUID, config_version_id: UUID) -> PublishFact | None: ...
