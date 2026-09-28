"""F008 preserves frozen v1-v7 HTTP and operation-task v1/v2/v3/v7 contracts."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v2.assets import AssetSummaryV2
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.contracts.v7.publication import CatalogPublicationTaskV7

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_operation_task_v1_v2_v3_v7_remain_unchanged_by_f008() -> None:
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
    v7 = json.loads(
        (
            ROOT
            / "specs/008-publish-catalog-handoff/contracts/catalog-publication-task.schema.json"
        ).read_text(encoding="utf-8")
    )
    assert v1["properties"]["schema_version"]["const"] == "1.0"
    assert v2["properties"]["operation"]["const"] == "index_document"
    assert v3["properties"]["operation"]["const"] == "classify_asset"
    assert v7["properties"]["operation"]["const"] == "catalog_publish"
    with pytest.raises(ValidationError):
        Layer1OperationTaskV1.model_validate(v3["examples"][0])
    with pytest.raises(ValidationError):
        Layer1OperationTaskV2.model_validate(v3["examples"][0])
    Layer1OperationTaskV3.model_validate(v3["examples"][0])
    with pytest.raises(ValidationError):
        CatalogPublicationTaskV7.model_validate(v3["examples"][0])


@pytest.mark.contract
def test_v1_sources_and_v2_through_v7_have_no_layer2_run_routes() -> None:
    surfaces = (
        ("specs/002-register-postgresql-source/contracts/openapi.yaml", "/api/v1/"),
        ("specs/003-discover-pdf-collection/contracts/openapi.yaml", "/api/v2/"),
        ("specs/004-discover-rest-mcp-capabilities/contracts/openapi.yaml", "/api/v3/"),
        ("specs/005-retrieve-documentation-context/contracts/openapi.yaml", "/api/v4/"),
        ("specs/006-semantic-metadata-classification/contracts/openapi.yaml", "/api/v5/"),
        ("specs/007-hitl-review-enrichment/contracts/openapi.yaml", "/api/v6/"),
        ("specs/008-publish-catalog-handoff/contracts/openapi.yaml", "/api/v7/"),
    )
    combined: set[str] = set()
    for relative, prefix in surfaces:
        document = yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))
        paths = document["paths"]
        assert all(path.startswith(prefix) for path in paths)
        combined |= set(paths)
    f001 = yaml.safe_load(
        (ROOT / "specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert all(path.startswith("/api/v1/") for path in f001["paths"])
    assert not any("/layer2/" in path for path in f001["paths"])
    assert not any("/layer2/" in path for path in combined)
    schema = str(AssetSummaryV2.model_json_schema())
    assert "PROCESSING_RUN" not in schema
