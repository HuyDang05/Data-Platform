from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

from data_platform.layer2_processing.m02_ingestion.infrastructure.db.models import (
    Base,
)


@pytest.mark.integration
def test_m02_revision_extends_one_layer2_head_and_owns_only_m02_tables() -> None:
    path = Path("src/migrations/layer2/versions/l2m02_0001_nosql_ingestion.py")
    spec = spec_from_file_location("l2m02_revision", path)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "l2m02_0001"
    assert module.down_revision == "l2m01_0001"
    assert len(Base.metadata.tables) == 9
    assert all(
        table.schema == "layer2_processing" and table.name.startswith("m02_")
        for table in Base.metadata.tables.values()
    )


@pytest.mark.integration
def test_m02_sql_metadata_has_no_raw_document_or_secret_columns() -> None:
    forbidden = {"raw_document", "credential", "atlas_uri", "connection_string"}
    columns = {column.name for table in Base.metadata.tables.values() for column in table.columns}
    assert forbidden.isdisjoint(columns)
