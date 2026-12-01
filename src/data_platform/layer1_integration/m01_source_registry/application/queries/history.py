"""Sanitized config and audit history queries."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.models import AccessContext
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer1_integration.m01_source_registry.application.projections import (
    AuditProjection,
)


class GetConfigHistory:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, source_id: UUID, context: AccessContext) -> Sequence[dict[str, object]]:
        with self._uow_factory() as uow:
            return uow.queries.config_history(context.organization_id, source_id)


class GetAuditHistory:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, source_id: UUID, context: AccessContext) -> Sequence[AuditProjection]:
        with self._uow_factory() as uow:
            return uow.queries.audit_history(context.organization_id, source_id)
