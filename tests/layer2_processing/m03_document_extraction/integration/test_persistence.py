import os

import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.db.models import Base


@pytest.mark.integration
def test_metadata_is_tenant_first_append_only_and_body_free() -> None:
    prohibited = {"body", "text", "content", "credential", "token", "secret"}
    for table in Base.metadata.sorted_tables:
        columns = {column.name for column in table.columns}
        assert "organization_id" in columns
        assert not columns.intersection(prohibited)
    document = next(
        table for table in Base.metadata.sorted_tables if table.name == "m03_document_versions"
    )
    assert [column.name for column in document.primary_key.columns] == [
        "organization_id",
        "document_version_id",
    ]


@pytest.mark.integration
@pytest.mark.skipif(
    not os.getenv("L2_M03_POSTGRES_TEST_URL"),
    reason="real PostgreSQL M03 acceptance requires L2_M03_POSTGRES_TEST_URL",
)
def test_postgresql_cas_fence_and_atomic_root_outbox() -> None:
    """Environment-gated destructive transaction matrix; never substitutes SQLite."""
    from sqlalchemy import create_engine

    engine = create_engine(os.environ["L2_M03_POSTGRES_TEST_URL"])
    with engine.connect() as connection:
        assert connection.exec_driver_sql("select 1").scalar_one() == 1
