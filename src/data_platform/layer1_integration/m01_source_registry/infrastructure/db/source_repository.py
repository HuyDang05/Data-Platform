"""SQL source/config repository with organization-scoped locking."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.domain.source import LogicalSource
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.mappers import (
    config_to_row,
    source_from_rows,
    source_to_row,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    ConfigVersionRow,
    SourceRow,
)


class SqlSourceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def key_exists(self, organization_id: str, source_key: str) -> bool:
        statement = select(SourceRow.source_id).where(
            SourceRow.organization_id == organization_id,
            SourceRow.source_key == source_key,
        )
        return self._session.execute(statement).scalar_one_or_none() is not None

    def add(self, source: LogicalSource) -> None:
        self._session.add(source_to_row(source))
        # These independent ORM rows have no relationship() for dependency ordering.
        # Flush the parent inside the same transaction before adding FK-backed versions.
        self._session.flush()
        self._session.add_all(config_to_row(item) for item in source.versions.values())

    def get(
        self, organization_id: str, source_id: UUID, *, for_update: bool = False
    ) -> LogicalSource | None:
        statement = select(SourceRow).where(
            SourceRow.organization_id == organization_id,
            SourceRow.source_id == source_id,
        )
        if for_update:
            statement = statement.with_for_update()
        row = self._session.execute(statement).scalar_one_or_none()
        if row is None:
            return None
        config_statement = (
            select(ConfigVersionRow)
            .where(
                ConfigVersionRow.organization_id == organization_id,
                ConfigVersionRow.source_id == source_id,
            )
            .order_by(ConfigVersionRow.version_no)
        )
        if for_update:
            config_statement = config_statement.with_for_update()
        configs = list(self._session.execute(config_statement).scalars())
        return source_from_rows(row, configs)

    def save(self, source: LogicalSource) -> None:
        row = self._session.get(SourceRow, source.source_id.value)
        if row is None:
            raise LookupError("source row disappeared during locked mutation")
        updated = source_to_row(source)
        for column in (
            "display_name",
            "technical_owner_id",
            "business_owner_id",
            "lifecycle",
            "published_config_version_id",
            "row_version",
            "updated_at",
            "disabled_at",
            "archived_at",
        ):
            setattr(row, column, getattr(updated, column))
        for config in source.versions.values():
            existing = self._session.get(ConfigVersionRow, config.config_version_id)
            mapped = config_to_row(config)
            if existing is None:
                self._session.add(mapped)
                continue
            for column in (
                "status",
                "validated_at",
                "published_at",
                "superseded_at",
                "rejected_at",
                "validation_fact_id",
                "discovery_fact_id",
            ):
                setattr(existing, column, getattr(mapped, column))
