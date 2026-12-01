from importlib import import_module

from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.models import Base


def test_m04_revision_follows_m03_and_owns_only_m04_tables() -> None:
    revision = import_module("migrations.layer2.versions.l2m04_0001_cleaning_normalization")
    assert revision.revision == "l2m04_0001"
    assert revision.down_revision == "l2m03_0001"
    names = {table.name for table in Base.metadata.sorted_tables}
    assert len(names) == 16
    assert all(name.startswith("m04_") for name in names)
