from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from data_platform.layer2_processing.m01_processing_workflow.infrastructure.db.models import Base


def test_migration_owns_only_m01_tables_and_exact_head() -> None:
    path = Path("src/migrations/layer2/versions/l2m01_0001_processing_workflow.py")
    spec = spec_from_file_location("l2m01_revision", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "l2m01_0001"
    assert module.down_revision is None
    assert all(
        table.schema == "layer2_processing" and table.name.startswith("m01_")
        for table in Base.metadata.tables.values()
    )
    assert len(Base.metadata.tables) >= 14
