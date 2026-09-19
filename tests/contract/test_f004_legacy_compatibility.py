"""F004 preserves frozen v1/v2/v3 HTTP and operation-task v1 contracts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v2.assets import AssetSummaryV2
from data_platform.layer1.contracts.v3.operations import OperationRunV3

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_operation_task_v1_is_unchanged_across_f001_f003_and_distinct_from_v2() -> None:
    v1_paths = (
        ROOT / "specs/002-register-postgresql-source/contracts/operation-task.schema.json",
        ROOT / "specs/003-discover-pdf-collection/contracts/operation-task.schema.json",
        ROOT / "specs/004-discover-rest-mcp-capabilities/contracts/operation-task.schema.json",
    )
    documents = [json.loads(path.read_text(encoding="utf-8")) for path in v1_paths]
    documents[0].pop("examples", None)
    assert documents[0] == documents[1] == documents[2]

    task_v2 = json.loads(
        (
            ROOT
            / "specs/005-retrieve-documentation-context/contracts/operation-task-v2.schema.json"
        ).read_text(encoding="utf-8")
    )
    assert task_v2["properties"]["schema_version"]["const"] == "2.0"
    assert task_v2["properties"]["operation"]["const"] == "index_document"
    assert "content" not in task_v2["properties"]
    assert "text" not in task_v2["properties"]
    with pytest.raises(ValidationError):
        Layer1OperationTaskV1.model_validate(
            {
                "schema_version": "2.0",
                "producer": "data-platform-api",
                "operation": "index_document",
                "run_id": "11111111-1111-4111-8111-111111111111",
                "source_id": "11111111-1111-4111-8111-111111111111",
                "configuration_version": 1,
                "scope_version": None,
                "environment_id": "data-platform-dev",
                "tenant_id": "local-demo",
                "correlation_id": "11111111-1111-4111-8111-111111111111",
                "idempotency_key": "f004-index-0001",
                "request_checksum": "a" * 64,
                "published_at": "2026-09-19T00:00:00Z",
                "deadline_at": "2026-09-19T00:05:00Z",
            }
        )


@pytest.mark.contract
def test_v1_v2_v3_http_surfaces_remain_closed_to_f004_index_routes() -> None:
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
    assert all(path.startswith("/api/v1/") for path in v1["paths"])
    assert all(path.startswith("/api/v2/") for path in v2["paths"])
    assert all(path.startswith("/api/v3/") for path in v3["paths"])
    combined = set(v1["paths"]) | set(v2["paths"]) | set(v3["paths"])
    assert not any("/context/" in path or path.endswith("/index") for path in combined)
    schema = str(AssetSummaryV2.model_json_schema())
    assert "INDEX_DOCUMENT" not in schema
    run_schema = str(OperationRunV3.model_json_schema())
    assert "index_document" not in run_schema
