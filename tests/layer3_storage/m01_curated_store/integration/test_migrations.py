from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine

from data_platform.layer3_storage.m01_curated_store.infrastructure.db.models import Base


@pytest.mark.integration
def test_independent_head_and_repeatable_metadata_creation() -> None:
    script = ScriptDirectory.from_config(Config("src/migrations/alembic-layer3-curated.ini"))
    assert script.get_heads() == ["l3m01_0004"]
    assert all(table.schema == "layer3_curated" for table in Base.metadata.tables.values())
    engine = create_engine("sqlite://")
    with engine.connect().execution_options(
        schema_translate_map={"layer3_curated": None}
    ) as connection:
        Base.metadata.create_all(connection, checkfirst=True)
        Base.metadata.create_all(connection, checkfirst=True)
    engine.dispose()


@pytest.mark.integration
def test_core_revision_has_roles_views_constraints_and_no_destructive_downgrade() -> None:
    source = Path("src/migrations/layer3/curated/versions/l3m01_0001_curated_core.py").read_text()
    for token in (
        "l3_m01_writer",
        "l3_m01_reader",
        "m01_current_memberships",
        "Base.metadata.create_all",
        "forward correction",
        "raise RuntimeError",
    ):
        assert token in source


@pytest.mark.integration
def test_body_lookup_indexes_cover_every_pushdown_key_and_build_concurrently() -> None:
    import importlib.util
    import inspect

    from data_platform.layer3_storage.m01_curated_store.infrastructure.db import projections

    path = Path("src/migrations/layer3/curated/versions/l3m01_0002_body_lookup_indexes.py")
    spec = importlib.util.spec_from_file_location("l3m01_0002", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.down_revision == "l3m01_0001"
    indexed = {key for _, keys in module.BODY_LOOKUP_INDEXES for key in keys}
    pushdown = inspect.getsource(projections._pushdown) + inspect.getsource(
        projections._optional_equal
    )
    for key in ("collection", "source_record_reference", "entity_id", "fact_key", "document_id"):
        assert f'"{key}"' in pushdown and key in indexed
    statement = module.index_statement("ix_example", ("entity_id",))
    assert statement.startswith("CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_example")
    assert "(organization_id, object_kind, (body ->> 'entity_id'))" in statement
    source = path.read_text(encoding="utf-8")
    assert "autocommit_block" in source and "forward correction" in source


@pytest.mark.integration
def test_entity_lookup_revision_adds_only_the_two_side_tables() -> None:
    import importlib.util

    path = Path("src/migrations/layer3/curated/versions/l3m01_0003_entity_lookup_keys.py")
    spec = importlib.util.spec_from_file_location("l3m01_0003", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.down_revision == "l3m01_0002"
    assert "varchar_pattern_ops" in module.PREFIX_INDEX
    source = path.read_text(encoding="utf-8")
    assert "tables=[RECORD_LOOKUP_KEYS, MEMBER_OUTPUT_REFS]" in source
    assert "raise RuntimeError" in source  # forward correction only


@pytest.mark.integration
def test_record_checksum_index_backs_list_entity_records() -> None:
    import importlib.util
    import inspect

    from data_platform.layer3_storage.m01_curated_store.infrastructure.db import projections

    path = Path("src/migrations/layer3/curated/versions/l3m01_0004_record_checksum_index.py")
    spec = importlib.util.spec_from_file_location("l3m01_0004", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.down_revision == "l3m01_0003"
    assert module.INDEX_STATEMENT.startswith("CREATE INDEX CONCURRENTLY IF NOT EXISTS")
    assert "(body ->> 'item_checksum')" in module.INDEX_STATEMENT
    assert '"item_checksum"' in inspect.getsource(projections._pushdown)
