import pytest

from data_platform.layer1_integration.m03_validation_discovery.infrastructure.db.models import Base


@pytest.mark.integration
def test_fifteen_owned_tables_and_ownership_prefix() -> None:
    tables = tuple(Base.metadata.tables.values())
    assert len(tables) == 15
    assert all(table.schema == "layer1_integration" for table in tables)
    assert all(table.name.startswith("m03_") for table in tables)
    names = {index.name for table in tables for index in table.indexes}
    assert "uq_m03_active_validation_config" in names
    assert "uq_m03_current_manifest" in names
    assert "uq_m03_active_reference" in names
    assert "uq_m03_outbox_effect" in names
