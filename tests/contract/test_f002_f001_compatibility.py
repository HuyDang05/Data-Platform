"""F001 HTTP and queue contracts remain closed while F002 uses v2 HTTP shapes."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from data_platform.layer1.contracts.assets import AssetSummary
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.sources import SourceSummary

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_operation_task_v1_wire_shape_is_semantically_unchanged() -> None:
    f001 = json.loads(
        (
            ROOT / "specs/002-register-postgresql-source/contracts/operation-task.schema.json"
        ).read_text(encoding="utf-8")
    )
    f002 = json.loads(
        (ROOT / "specs/003-discover-pdf-collection/contracts/operation-task.schema.json").read_text(
            encoding="utf-8"
        )
    )
    f001.pop("examples", None)

    assert f002 == f001
    assert tuple(Layer1OperationTaskV1.model_fields) == tuple(f001["required"])
    assert (
        not {
            "source_type",
            "endpoint_origin",
            "bucket",
            "credential_ref",
            "metadata",
            "issues",
        }
        & Layer1OperationTaskV1.model_fields.keys()
    )


@pytest.mark.contract
def test_v1_models_and_reviewed_openapi_remain_postgresql_only() -> None:
    openapi = yaml.safe_load(
        (ROOT / "specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    schemas = openapi["components"]["schemas"]

    assert schemas["SourceSummary"]["properties"]["source_type"] == {"const": "POSTGRESQL"}
    assert schemas["AssetSummary"]["properties"]["asset_type"]["enum"] == ["TABLE", "VIEW"]
    with pytest.raises(ValidationError):
        SourceSummary.model_validate(
            {
                "source_id": "11111111-1111-4111-8111-111111111111",
                "name": "pdf-demo",
                "source_type": "PDF_COLLECTION",
                "lifecycle": "DRAFT",
                "health": "UNKNOWN",
                "configuration_version": 1,
                "scope_version": 1,
                "created_at": "2026-09-15T00:00:00Z",
                "updated_at": "2026-09-15T00:00:00Z",
            }
        )
    assert "PDF_DOCUMENT" not in str(AssetSummary.model_json_schema())
