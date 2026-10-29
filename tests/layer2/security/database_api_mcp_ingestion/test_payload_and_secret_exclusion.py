from pathlib import Path

import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain.errors import IngestionError
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.db.models import Base
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.messaging.serialization import (
    serialize_safe_mapping,
)


@pytest.mark.security
def test_sql_and_message_surfaces_exclude_raw_and_secret_canaries() -> None:
    column_names = {
        column.name for table in Base.metadata.tables.values() for column in table.columns
    }
    assert {"raw_document", "credential", "atlas_uri", "connection_string"}.isdisjoint(column_names)
    for key in ("raw_document", "credential", "atlas_uri", "secret"):
        with pytest.raises(IngestionError):
            serialize_safe_mapping({key: "CANARY-DO-NOT-LEAK"})


@pytest.mark.security
def test_source_contains_no_literal_atlas_credential_canary() -> None:
    source = "\n".join(
        path.read_text(encoding="utf-8")
        for path in Path("src/data_platform/layer2/database_api_mcp_ingestion").rglob("*.py")
    )
    assert "mongodb+srv://reader:" not in source
    assert "CANARY-DO-NOT-LEAK" not in source
