"""Organization-scoped SQL query projections."""

from __future__ import annotations

import base64
import json
from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.application.commands._support import (
    project_source,
)
from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    AuditProjection,
    SourceFilter,
    SourcePage,
    SourceProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import ObservedHealth
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    AuditEventRow,
    ConfigVersionRow,
    HealthProjectionRow,
    SourceRow,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.source_repository import (
    SqlSourceRepository,
)


def _cursor(created_at: str, source_id: UUID) -> str:
    value = json.dumps([created_at, str(source_id)], separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _decode_cursor(value: str) -> tuple[datetime, UUID]:
    padded = value + "=" * (-len(value) % 4)
    created_at, source_id = json.loads(base64.urlsafe_b64decode(padded).decode())
    return datetime.fromisoformat(str(created_at)), UUID(str(source_id))


class SqlSourceQueryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._sources = SqlSourceRepository(session)

    def get_projection(self, organization_id: str, source_id: UUID) -> SourceProjection | None:
        source = self._sources.get(organization_id, source_id)
        if source is None:
            return None
        health = self._session.get(HealthProjectionRow, source_id)
        observed = ObservedHealth(health.observed_health) if health else None
        context = AccessContext(organization_id, "query", frozenset(), UUID(int=0), UUID(int=0))
        return project_source(source, context, observed_health=observed)

    def list_sources(self, filters: SourceFilter) -> SourcePage:
        statement = select(SourceRow).where(SourceRow.organization_id == filters.organization_id)
        if filters.source_type is not None:
            statement = statement.where(SourceRow.source_type == filters.source_type.value)
        if filters.lifecycle is not None:
            statement = statement.where(SourceRow.lifecycle == filters.lifecycle.value)
        if filters.owner_id is not None:
            statement = statement.where(
                or_(
                    SourceRow.technical_owner_id == filters.owner_id,
                    SourceRow.business_owner_id == filters.owner_id,
                )
            )
        if filters.display_name is not None:
            statement = statement.where(SourceRow.display_name.ilike(f"%{filters.display_name}%"))
        if filters.observed_health is not None:
            statement = statement.join(
                HealthProjectionRow, HealthProjectionRow.source_id == SourceRow.source_id
            ).where(HealthProjectionRow.observed_health == filters.observed_health.value)
        if filters.cursor:
            created_at, source_id = _decode_cursor(filters.cursor)
            statement = statement.where(
                or_(
                    SourceRow.created_at > created_at,
                    and_(SourceRow.created_at == created_at, SourceRow.source_id > source_id),
                )
            )
        rows = list(
            self._session.execute(
                statement.order_by(SourceRow.created_at, SourceRow.source_id).limit(
                    filters.page_size + 1
                )
            ).scalars()
        )
        has_more = len(rows) > filters.page_size
        rows = rows[: filters.page_size]
        items = tuple(
            projection
            for row in rows
            if (projection := self.get_projection(filters.organization_id, row.source_id))
            is not None
        )
        next_cursor = None
        if has_more and rows:
            next_cursor = _cursor(rows[-1].created_at.isoformat(), rows[-1].source_id)
        return SourcePage(items, next_cursor)

    def config_history(self, organization_id: str, source_id: UUID) -> Sequence[dict[str, object]]:
        rows = self._session.execute(
            select(ConfigVersionRow)
            .where(
                ConfigVersionRow.organization_id == organization_id,
                ConfigVersionRow.source_id == source_id,
            )
            .order_by(ConfigVersionRow.version_no)
        ).scalars()
        return tuple(
            {
                "config_version_id": str(row.config_version_id),
                "version_no": row.version_no,
                "status": row.status,
                "source_type": row.source_type,
                "endpoint": dict(row.endpoint),
                "scope": dict(row.scope),
                "credential_ref_id": str(row.credential_ref_id),
                "credential_type": row.credential_type,
                "tls_profile_ref": row.tls_profile_ref,
                "adapter_pin": row.adapter_pin,
                "canonical_hash": row.canonical_hash,
                "change_summary": row.change_summary,
                "created_by": row.created_by,
                "created_at": row.created_at.isoformat(),
            }
            for row in rows
        )

    def audit_history(self, organization_id: str, source_id: UUID) -> Sequence[AuditProjection]:
        rows = self._session.execute(
            select(AuditEventRow)
            .where(
                AuditEventRow.organization_id == organization_id,
                AuditEventRow.source_id == source_id,
            )
            .order_by(AuditEventRow.occurred_at, AuditEventRow.event_id)
        ).scalars()
        return tuple(
            AuditProjection(
                row.event_id,
                row.principal_id,
                row.action,
                row.result,
                row.reason,
                row.request_id,
                row.correlation_id,
                row.occurred_at,
            )
            for row in rows
        )
