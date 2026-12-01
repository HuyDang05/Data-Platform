"""Sanitized query projections and stable paging inputs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    AllowedAction,
    ObservedHealth,
    SourceKind,
    SourceLifecycle,
    SourceType,
)


@dataclass(frozen=True, slots=True)
class SourceProjection:
    source_id: UUID
    source_key: str
    display_name: str
    source_type: SourceType
    source_kind: SourceKind
    lifecycle: SourceLifecycle
    technical_owner_id: str
    business_owner_id: str | None
    published_config_version: int | None
    observed_health: ObservedHealth | None
    allowed_actions: tuple[AllowedAction, ...]
    row_version: int
    etag: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class SourceFilter:
    organization_id: str
    source_type: SourceType | None = None
    lifecycle: SourceLifecycle | None = None
    observed_health: ObservedHealth | None = None
    owner_id: str | None = None
    display_name: str | None = None
    cursor: str | None = None
    page_size: int = 50

    def __post_init__(self) -> None:
        if not 1 <= self.page_size <= 200:
            raise ValueError("page_size must be 1-200")


@dataclass(frozen=True, slots=True)
class SourcePage:
    items: tuple[SourceProjection, ...]
    next_cursor: str | None


@dataclass(frozen=True, slots=True)
class AuditProjection:
    event_id: UUID
    principal_id: str
    action: str
    result: str
    reason: str | None
    request_id: UUID
    correlation_id: UUID
    occurred_at: datetime
