import importlib

from data_platform.layer2_processing.m07_chunking_embedding.infrastructure.db.models import Base


def test_migration_owns_only_m07_tables_and_is_roll_forward() -> None:
    module = importlib.import_module("migrations.layer2.versions.l2m07_0001_chunking_embedding")
    assert module.down_revision == "l2m06_0001"
    assert len(Base.metadata.tables) == 14
    assert all(table.name.startswith("m07_") for table in Base.metadata.tables.values())
