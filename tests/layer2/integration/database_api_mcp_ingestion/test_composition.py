from pathlib import Path

import pytest

from data_platform.layer2.database_api_mcp_ingestion.composition import (
    DatabaseApiMcpIngestionGate,
    build_database_api_mcp_ingestion_composition,
)
from tests.layer2.fixtures.database_api_mcp_ingestion.builders import FakeReader


@pytest.mark.integration
def test_m02_composition_requires_all_gates_and_stays_module_local(tmp_path: Path) -> None:
    reader = FakeReader([])
    with pytest.raises(ValueError, match="CP-L2-00"):
        build_database_api_mcp_ingestion_composition(
            DatabaseApiMcpIngestionGate(False, True, True, "checkpoint"),
            reader=reader,
            local_content_root=tmp_path,
        )
    composition = build_database_api_mcp_ingestion_composition(
        DatabaseApiMcpIngestionGate(True, True, True, "checkpoint"),
        reader=reader,
        local_content_root=tmp_path,
    )
    assert not composition.runtime_mounted


@pytest.mark.integration
def test_local_content_adapter_is_forbidden_in_production(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="forbidden in production"):
        build_database_api_mcp_ingestion_composition(
            DatabaseApiMcpIngestionGate(True, True, True, "production"),
            reader=FakeReader([]),
            local_content_root=tmp_path,
        )
