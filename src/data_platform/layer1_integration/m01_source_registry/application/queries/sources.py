"""Organization-scoped source detail and list queries."""

from __future__ import annotations

from dataclasses import replace
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    allowed_actions,
)
from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    SourceFilter,
    SourcePage,
    SourceProjection,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError


class GetSource:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, source_id: UUID, context: AccessContext) -> SourceProjection:
        with self._uow_factory() as uow:
            projection = uow.queries.get_projection(context.organization_id, source_id)
        if projection is None:
            raise SourceRegistryError("L1-SOURCE-NOT-FOUND", "source was not found", status=404)
        return replace(
            projection,
            allowed_actions=allowed_actions(context, projection.lifecycle),
        )


class ListSources:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, filters: SourceFilter, context: AccessContext) -> SourcePage:
        if filters.organization_id != context.organization_id:
            raise SourceRegistryError("L1-FORBIDDEN", "action is not authorized", status=403)
        with self._uow_factory() as uow:
            page = uow.queries.list_sources(filters)
        return SourcePage(
            tuple(
                replace(item, allowed_actions=allowed_actions(context, item.lifecycle))
                for item in page.items
            ),
            page.next_cursor,
        )
