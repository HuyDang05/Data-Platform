"""Independent M02 migration chain: heads, version table, forward-only history."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect

from data_platform.foundation.infrastructure.db.migrations import (
    Layer3VectorMigrationRunner,
    SqlLayer3VectorMigrationHeadReader,
)
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import metadata
from tests.layer3_storage.support.vector_index_support import postgres_url

VERSIONS = Path("src/migrations/layer3/vector/versions")


@pytest.mark.integration
def test_independent_ordered_chain_and_version_table() -> None:
    script = ScriptDirectory.from_config(Config("src/migrations/alembic-layer3-vector.ini"))
    assert script.get_heads() == ["l3m02_0004"]
    chain = [revision.revision for revision in script.walk_revisions()]
    assert chain == ["l3m02_0004", "l3m02_0003", "l3m02_0002", "l3m02_0001"]
    ini = Path("src/migrations/alembic-layer3-vector.ini").read_text(encoding="utf-8")
    assert "version_table = alembic_version_l3_m02" in ini
    assert "version_table_schema = layer3_vector" in ini
    assert all(table.schema == "layer3_vector" for table in metadata.tables.values())
    reader = SqlLayer3VectorMigrationHeadReader(create_engine("sqlite://"))
    assert reader._version_table == "alembic_version_l3_m02"
    assert Layer3VectorMigrationRunner.__mro__[1].__name__ == "MigrationRunner"


@pytest.mark.integration
def test_fresh_and_repeated_metadata_creation_is_idempotent() -> None:
    engine = create_engine("sqlite://")
    with engine.connect().execution_options(
        schema_translate_map={"layer3_vector": None}
    ) as connection:
        metadata.create_all(connection, checkfirst=True)
        metadata.create_all(connection, checkfirst=True)
        assert "m02_dense_vectors" in inspect(connection).get_table_names()
    engine.dispose()


@pytest.mark.integration
def test_revisions_are_forward_corrective_and_capability_gated() -> None:
    sources = {path.name: path.read_text(encoding="utf-8") for path in VERSIONS.glob("*.py")}
    assert len(sources) == 4
    for source in sources.values():
        assert "raise RuntimeError" in source and "forward correction" in source
        assert "DROP TABLE" not in source.upper()
    dense = sources["l3m02_0003_dense_search.py"]
    assert "CREATE EXTENSION IF NOT EXISTS vector" in dense
    assert "vector_cosine_ops" in dense and "ARRAY[0,5,0]" in dense
    assert "ARRAY[0,7,0]" in sources["l3m02_0004_sparse_projection.py"]
    assert "term_id + 1" in sources["l3m02_0004_sparse_projection.py"]


@pytest.mark.integration
def test_real_postgres_fresh_and_repeated_upgrade() -> None:
    url = postgres_url()
    if url is None:
        pytest.skip("BLOCKED: no disposable PostgreSQL/pgvector target (CP00)")
    engine = create_engine(url)
    first = Layer3VectorMigrationRunner(engine).upgrade()
    second = Layer3VectorMigrationRunner(engine).upgrade()
    assert first.current_heads == second.current_heads == frozenset({"l3m02_0004"})
    assert second.applied is False
