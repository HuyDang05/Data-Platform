import pytest

from data_platform.layer1.connector_adapters.infrastructure.postgresql.validation_discovery import (
    METADATA_QUERIES,
    assert_metadata_only,
)


@pytest.mark.integration
def test_postgresql_queries_are_bounded_metadata_only() -> None:
    assert_metadata_only(METADATA_QUERIES[1:])
    assert all(
        "information_schema" in query.lower() or "pg_catalog" in query.lower()
        for query in METADATA_QUERIES[1:]
    )
    with pytest.raises(ValueError):
        assert_metadata_only(("SELECT * FROM public.customers",))
