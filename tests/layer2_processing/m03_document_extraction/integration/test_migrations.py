from importlib import import_module

import pytest

from data_platform.layer2_processing.m03_document_extraction.infrastructure.db.models import Base


@pytest.mark.integration
def test_m03_revision_follows_m02_and_contains_only_m03_tables() -> None:
    revision = import_module("migrations.layer2.versions.l2m03_0001_document_extraction")
    assert revision.revision == "l2m03_0001"
    assert revision.down_revision == "l2m02_0001"
    assert Base.metadata.tables
    assert all(table.name.startswith("m03_") for table in Base.metadata.sorted_tables)
    with pytest.raises(RuntimeError, match="preserved"):
        revision.downgrade()
