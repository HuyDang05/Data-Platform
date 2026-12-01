"""Fresh-database DDL shape test independent of local Docker availability."""

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import Base

pytestmark = pytest.mark.integration


def test_empty_database_plan_contains_all_owned_tables_and_schema() -> None:
    statements = [
        str(CreateTable(table).compile(dialect=postgresql.dialect()))
        for table in Base.metadata.sorted_tables
    ]
    assert len(statements) == 7
    assert all("layer1_integration." in statement for statement in statements)
