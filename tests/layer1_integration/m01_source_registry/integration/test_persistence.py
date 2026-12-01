"""Persistence mapping and PostgreSQL DDL contract tests."""

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from data_platform.layer1_integration.m01_source_registry.infrastructure.db.mappers import (
    config_from_row,
    config_to_row,
    source_from_rows,
    source_to_row,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import Base
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.source_repository import (
    SqlSourceRepository,
)
from tests.layer1_integration.m01_source_registry.unit.helpers import source

pytestmark = pytest.mark.integration


def test_seven_owned_tables_compile_for_postgresql() -> None:
    assert len(Base.metadata.tables) == 7
    assert all(name.startswith("layer1_integration.m01_") for name in Base.metadata.tables)
    ddl = "\n".join(
        str(CreateTable(table).compile(dialect=postgresql.dialect()))
        for table in Base.metadata.sorted_tables
    )
    assert "JSONB" in ddl
    assert "m01_source_config_versions" in ddl


def test_aggregate_round_trips_without_orm_leakage() -> None:
    aggregate = source()
    source_row = source_to_row(aggregate)
    config_rows = [config_to_row(config) for config in aggregate.versions.values()]

    restored = source_from_rows(source_row, config_rows)

    assert restored.source_id == aggregate.source_id
    assert restored.versions[1] == aggregate.versions[1]
    assert config_from_row(config_rows[0]).configuration == aggregate.versions[1].configuration


def test_new_source_row_is_flushed_before_foreign_keyed_config_rows() -> None:
    calls: list[str] = []

    class RecordingSession:
        def add(self, value: object) -> None:
            del value
            calls.append("source")

        def flush(self) -> None:
            calls.append("flush")

        def add_all(self, values: object) -> None:
            list(values)  # consume the mapper generator
            calls.append("configs")

    repository = SqlSourceRepository(RecordingSession())  # type: ignore[arg-type]
    repository.add(source())

    assert calls == ["source", "flush", "configs"]
