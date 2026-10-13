"""PostgreSQL metadata-only validation/discovery adapter."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import psycopg

METADATA_QUERIES = (
    "SELECT current_database(), current_user, version()",
    "SELECT nspname FROM pg_catalog.pg_namespace ORDER BY nspname",
    "SELECT schemaname, tablename FROM pg_catalog.pg_tables ORDER BY schemaname, tablename",
    "SELECT table_schema, table_name, column_name, ordinal_position, data_type, is_nullable "
    "FROM information_schema.columns ORDER BY table_schema, table_name, ordinal_position",
)
FORBIDDEN_SQL = ("SELECT * FROM", "INSERT ", "UPDATE ", "DELETE ", "COPY ", "CALL ")


class PostgreSQLValidationDiscoveryAdapter:
    def __init__(self, connect: Callable[..., psycopg.Connection[Any]] = psycopg.connect) -> None:
        self._connect = connect

    def validate(self, connection_info: dict[str, object]) -> dict[str, object]:
        with self._connect(**connection_info, autocommit=False) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            row = connection.execute(METADATA_QUERIES[0]).fetchone()
            connection.rollback()
        return {"status": "AVAILABLE", "database": str(row[0]) if row else None}

    def discover(
        self,
        connection_info: dict[str, object],
        *,
        include_schemas: tuple[str, ...] | None = None,
        page_size: int = 1000,
    ) -> list[tuple[object, ...]]:
        if not 1 <= page_size <= 1000:
            raise ValueError("page size must be 1..1000")
        query = METADATA_QUERIES[3]
        parameters: tuple[object, ...] | None = None
        if include_schemas:
            query = query.replace(" ORDER BY", " WHERE table_schema = ANY(%s) ORDER BY", 1)
            # psycopg adapts a list to PostgreSQL text[], while a tuple is a record.
            parameters = (list(include_schemas),)
        assert_metadata_only((query,))
        with self._connect(**connection_info, autocommit=False) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            cursor = connection.cursor()
            cursor.execute(query, parameters)
            rows = cursor.fetchmany(page_size)
            connection.rollback()
        return list(rows)


def assert_metadata_only(statements: tuple[str, ...]) -> None:
    for statement in statements:
        normalized = " ".join(statement.upper().split())
        if any(token in normalized for token in FORBIDDEN_SQL):
            raise ValueError("business-row or mutation SQL is forbidden")
        if "PG_CATALOG" not in normalized and "INFORMATION_SCHEMA" not in normalized:
            raise ValueError("only PostgreSQL metadata schemas may be queried")
