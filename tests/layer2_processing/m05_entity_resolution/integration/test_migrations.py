from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from data_platform.layer2_processing.m05_entity_resolution.infrastructure.db.models import Base


def test_migration_follows_m04_and_owns_only_m05_tables() -> None:
    path = Path("src/migrations/layer2/versions/l2m05_0001_entity_resolution.py")
    spec = spec_from_file_location("l2m05_migration", path)
    assert spec and spec.loader
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "l2m05_0001" and module.down_revision == "l2m04_0001"
    assert Base.metadata.tables and all(
        table.name.startswith("m05_") for table in Base.metadata.tables.values()
    )
