from importlib import import_module

import pytest

from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.models import Base


def test_m06_migration_owns_only_m06_tables_and_is_roll_forward() -> None:
    assert Base.metadata.tables
    assert all(table.name.startswith("m06_") for table in Base.metadata.tables.values())
    assert all("organization_id" in table.c for table in Base.metadata.tables.values())
    migration = import_module("migrations.layer2.versions.l2m06_0001_semantic_enrichment")
    assert migration.revision == "l2m06_0001"
    assert migration.down_revision == "l2w4_0001"
    with pytest.raises(RuntimeError, match="roll-forward"):
        migration.downgrade()
