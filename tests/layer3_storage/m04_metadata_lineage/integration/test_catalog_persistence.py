from pathlib import Path

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.cursors import (
    CursorPayload,
    SignedCursorCodec,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.models import (
    LAYER3_CATALOG_SCHEMA,
    Base,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.runtime import (
    build_catalog_runtime,
)


@pytest.mark.integration
def test_catalog_metadata_owns_expected_schema_and_tables() -> None:
    assert Base.metadata.schema == LAYER3_CATALOG_SCHEMA
    names = {table.name for table in Base.metadata.sorted_tables}
    assert {
        "m04_manifests",
        "m04_jobs",
        "m04_checkpoints",
        "m04_receipts",
        "m04_current_heads",
        "m04_artifact_catalog",
        "m04_source_references",
        "m04_evidence_pointers",
        "m04_lineage_edges",
        "m04_inbox",
        "m04_outbox",
        "m04_reconciliation_cursors",
        "m04_resync_requests",
    }.issubset(names)
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))
        assert "layer3_catalog" in ddl


@pytest.mark.integration
def test_signed_cursor_is_tenant_and_kind_bound() -> None:
    codec = SignedCursorCodec(b"a" * 32)
    token = codec.encode(CursorPayload("org-a", "LINEAGE", "edge-7"))
    assert codec.decode(token, "org-a", "LINEAGE").position == "edge-7"
    with pytest.raises(ValueError, match="CURSOR_BINDING_MISMATCH"):
        codec.decode(token, "org-b", "LINEAGE")


@pytest.mark.integration
def test_unconfigured_runtime_is_truthful_and_migration_exists() -> None:
    assert build_catalog_runtime(None).capability == "NOT_CONFIGURED"
    assert Path("src/migrations/layer3/catalog/versions/l3m04_0001_catalog_core.py").is_file()
