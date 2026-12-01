"""Sanitized domain facts emitted by M01 decisions."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from types import MappingProxyType
from typing import Any
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.enums import ObservedHealth


@dataclass(frozen=True, slots=True)
class AuditFact:
    event_id: UUID
    organization_id: str
    source_id: UUID | None
    principal_id: str
    action: str
    result: str
    before_hash: str | None
    after_hash: str | None
    reason: str | None
    request_id: UUID
    correlation_id: UUID
    occurred_at: datetime
    safe_metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "safe_metadata", MappingProxyType(dict(self.safe_metadata)))


@dataclass(frozen=True, slots=True)
class OutboxFact:
    event_id: UUID
    organization_id: str
    source_id: UUID
    config_version_id: UUID | None
    event_type: str
    payload: Mapping[str, Any]
    request_id: UUID
    correlation_id: UUID
    causation_id: UUID | None
    occurred_at: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "payload", MappingProxyType(dict(self.payload)))


@dataclass(frozen=True, slots=True)
class HealthProjection:
    source_id: UUID
    organization_id: str
    observed_health: ObservedHealth
    upstream_revision: str
    observed_at: datetime
    received_at: datetime


@dataclass(frozen=True, slots=True)
class RevokeOutcomeProjection:
    outcome_id: UUID
    intent_id: UUID
    source_id: UUID
    status: str
    correlation_id: UUID
    occurred_at: datetime
