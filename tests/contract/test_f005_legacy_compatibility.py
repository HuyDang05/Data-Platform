"""F005 preserves frozen v1-v4 HTTP and operation-task v1/v2 contracts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v2.assets import AssetSummaryV2
from data_platform.layer1.contracts.v3.operations import OperationRunV3
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_operation_task_v1_and_v2_remain_distinct_from_v3() -> None:
    v1 = json.loads(
        (
            ROOT / "specs/004-discover-rest-mcp-capabilities/contracts/operation-task.schema.json"
        ).read_text(encoding="utf-8")
    )
    v2 = json.loads(
        (
            ROOT
            / "specs/005-retrieve-documentation-context/contracts/operation-task-v2.schema.json"
        ).read_text(encoding="utf-8")
    )
    v3 = json.loads(
        (
            ROOT
            / "specs/006-semantic-metadata-classification/contracts/operation-task-v3.schema.json"
        ).read_text(encoding="utf-8")
    )
    assert v1["properties"]["schema_version"]["const"] == "1.0"
    assert v2["properties"]["schema_version"]["const"] == "2.0"
    assert v2["properties"]["operation"]["const"] == "index_document"
    assert v3["properties"]["schema_version"]["const"] == "3.0"
    assert v3["properties"]["operation"]["const"] == "classify_asset"
    assert "sample" not in v3["properties"]
    assert "prompt" not in v3["properties"]
    assert "chunk" not in v3["properties"]
    with pytest.raises(ValidationError):
        Layer1OperationTaskV1.model_validate(v3["examples"][0])
    with pytest.raises(ValidationError):
        Layer1OperationTaskV2.model_validate(v3["examples"][0])


@pytest.mark.contract
def test_v1_v2_v3_v4_http_surfaces_remain_closed_to_f005_classify_routes() -> None:
    v1 = yaml.safe_load(
        (ROOT / "specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    v2 = yaml.safe_load(
        (ROOT / "specs/003-discover-pdf-collection/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    v3 = yaml.safe_load(
        (ROOT / "specs/004-discover-rest-mcp-capabilities/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    v4 = yaml.safe_load(
        (ROOT / "specs/005-retrieve-documentation-context/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert all(path.startswith("/api/v1/") for path in v1["paths"])
    assert all(path.startswith("/api/v2/") for path in v2["paths"])
    assert all(path.startswith("/api/v3/") for path in v3["paths"])
    assert all(path.startswith("/api/v4/") for path in v4["paths"])
    combined = set(v1["paths"]) | set(v2["paths"]) | set(v3["paths"]) | set(v4["paths"])
    assert not any("/classifications" in path for path in combined)
    schema = str(AssetSummaryV2.model_json_schema())
    assert "CLASSIFY_ASSET" not in schema
    run_schema = str(OperationRunV3.model_json_schema())
    assert "classify_asset" not in run_schema
