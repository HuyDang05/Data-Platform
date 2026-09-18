"""F003 preserves frozen v1/v2 HTTP and operation-task v1 contracts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer1.contracts.v2.assets import AssetSummaryV2
from data_platform.layer1.contracts.v2.sources import SourceSummaryV2

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_operation_task_v1_is_semantically_identical_across_f001_f002_f003() -> None:
    paths = (
        ROOT / "specs/002-register-postgresql-source/contracts/operation-task.schema.json",
        ROOT / "specs/003-discover-pdf-collection/contracts/operation-task.schema.json",
        ROOT / "specs/004-discover-rest-mcp-capabilities/contracts/operation-task.schema.json",
    )
    documents = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    documents[0].pop("examples", None)

    assert documents[0] == documents[1] == documents[2]


@pytest.mark.contract
def test_v2_source_and_asset_models_remain_closed_to_f003_types() -> None:
    with pytest.raises(ValidationError):
        SourceSummaryV2.model_validate(
            {
                "source_id": "11111111-1111-4111-8111-111111111111",
                "name": "rest-demo",
                "source_type": "REST_API",
                "lifecycle": "DRAFT",
                "health": "UNKNOWN",
                "configuration_version": 1,
                "scope_version": 1,
                "created_at": "2026-09-18T00:00:00Z",
                "updated_at": "2026-09-18T00:00:00Z",
            }
        )
    schema = str(AssetSummaryV2.model_json_schema())
    assert "API_OPERATION" not in schema
    assert "MCP_RESOURCE" not in schema
    assert "MCP_TOOL" not in schema
