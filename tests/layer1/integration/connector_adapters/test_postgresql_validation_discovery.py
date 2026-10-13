import pytest

from data_platform.layer1.connector_adapters.infrastructure.postgresql.validation_discovery import (
    METADATA_QUERIES,
    PostgreSQLValidationDiscoveryAdapter,
    assert_metadata_only,
)


class _Cursor:
    def __init__(self) -> None:
        self.statement = ""
        self.parameters: object = None

    def execute(self, statement: str, parameters: object = None) -> None:
        self.statement = statement
        self.parameters = parameters

    def fetchmany(self, page_size: int) -> list[tuple[object, ...]]:
        del page_size
        return [("public", "customers", "id", 1, "uuid", "NO")]


class _Connection:
    def __init__(self) -> None:
        self.metadata_cursor = _Cursor()

    def __enter__(self) -> "_Connection":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def execute(self, statement: str) -> None:
        assert statement == "SET TRANSACTION READ ONLY"

    def cursor(self) -> _Cursor:
        return self.metadata_cursor

    def rollback(self) -> None:
        return None


@pytest.mark.integration
def test_postgresql_queries_are_bounded_metadata_only() -> None:
    assert_metadata_only(METADATA_QUERIES[1:])
    assert all(
        "information_schema" in query.lower() or "pg_catalog" in query.lower()
        for query in METADATA_QUERIES[1:]
    )
    with pytest.raises(ValueError):
        assert_metadata_only(("SELECT * FROM public.customers",))


def test_postgresql_discovery_scopes_schema_in_the_metadata_query() -> None:
    connection = _Connection()
    adapter = PostgreSQLValidationDiscoveryAdapter(connect=lambda **_: connection)  # type: ignore[arg-type]

    rows = adapter.discover({}, include_schemas=("public",), page_size=100)

    assert rows[0][1] == "customers"
    assert "table_schema = ANY" in connection.metadata_cursor.statement
    assert connection.metadata_cursor.parameters == (["public"],)
