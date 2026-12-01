"""Shared command helpers kept inside the M01 application boundary."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    allowed_actions,
)
from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWork,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.runtime import (
    Uuid7Generator,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    SourceProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import ObservedHealth
from data_platform.layer1_integration.m01_source_registry.domain.events import AuditFact, OutboxFact
from data_platform.layer1_integration.m01_source_registry.domain.source import LogicalSource


def project_source(
    source: LogicalSource,
    context: AccessContext,
    *,
    observed_health: ObservedHealth | None = None,
) -> SourceProjection:
    published = next(
        (
            version.version_no
            for version in source.versions.values()
            if version.config_version_id == source.published_config_version_id
        ),
        None,
    )
    return SourceProjection(
        source_id=source.source_id.value,
        source_key=source.source_key.value,
        display_name=source.display_name.value,
        source_type=source.source_type,
        source_kind=source.source_kind,
        lifecycle=source.lifecycle,
        technical_owner_id=source.technical_owner_id.value,
        business_owner_id=(source.business_owner_id.value if source.business_owner_id else None),
        published_config_version=published,
        observed_health=observed_health,
        allowed_actions=allowed_actions(context, source.lifecycle),
        row_version=source.row_version,
        etag=source.etag,
        created_at=source.created_at,
        updated_at=source.updated_at,
    )


def projection_body(projection: SourceProjection) -> dict[str, Any]:
    body = asdict(projection)
    body["schema_version"] = "1.0"
    body["source_id"] = str(projection.source_id)
    body["source_type"] = projection.source_type.value
    body["source_kind"] = projection.source_kind.value
    body["lifecycle"] = projection.lifecycle.value
    body["observed_health"] = (
        projection.observed_health.value if projection.observed_health else None
    )
    body["allowed_actions"] = [action.value for action in projection.allowed_actions]
    body["created_at"] = projection.created_at.isoformat()
    body["updated_at"] = projection.updated_at.isoformat()
    return body


def append_mutation_effects(
    uow: UnitOfWork,
    *,
    source: LogicalSource,
    context: AccessContext,
    occurred_at: Any,
    action: str,
    event_type: str,
    before_hash: str | None,
    after_hash: str,
    reason: str | None,
    payload: dict[str, Any],
    uuid7: Uuid7Generator,
    config_version_id: UUID | None = None,
) -> None:
    uow.audit.append(
        AuditFact(
            uuid7(),
            context.organization_id,
            source.source_id.value,
            context.principal_id,
            action,
            "COMMITTED",
            before_hash,
            after_hash,
            reason,
            context.request_id,
            context.correlation_id,
            occurred_at,
        )
    )
    uow.outbox.append(
        OutboxFact(
            uuid7(),
            context.organization_id,
            source.source_id.value,
            config_version_id,
            event_type,
            payload,
            context.request_id,
            context.correlation_id,
            None,
            occurred_at,
        )
    )
