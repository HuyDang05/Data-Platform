"""Reviewed F007 v7 OpenAPI, publication task, ProcessingPlan, and events."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator
from scripts.verify_contracts import (
    F007_EVENTS_SCHEMA,
    F007_PLAN_SCHEMA,
    F007_REVIEWED_OPENAPI,
    F007_TASK_SCHEMA,
    verify_reviewed_f007_contracts,
)


@pytest.mark.contract
def test_f007_openapi_task_plan_and_events_are_valid() -> None:
    report = verify_reviewed_f007_contracts()

    assert report.openapi_operations >= 4
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f007_contract_is_v7_only_without_layer2_execution() -> None:
    document = yaml.safe_load(F007_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    assert paths and all(path.startswith("/api/v7/") for path in paths)
    dumped = " ".join(paths)
    assert ":publish" in dumped
    assert "processing-plans" in dumped
    assert "classify_asset" not in dumped
    assert "review-tasks" not in dumped


@pytest.mark.contract
def test_processing_plan_schema_is_v1_and_forbids_secret_fields() -> None:
    schema = json.loads(F007_PLAN_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["properties"]["schema_version"]["const"] == "1.0"
    assert "password" not in schema["properties"]
    assert "not" in schema


@pytest.mark.contract
def test_publication_task_is_catalog_publish_not_operation_v3() -> None:
    schema = json.loads(F007_TASK_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert schema["properties"]["operation"]["const"] == "catalog_publish"
    assert schema["properties"]["schema_version"]["const"] == "7.0"


@pytest.mark.contract
def test_published_event_requires_plan_and_catalog_ref() -> None:
    schema = json.loads(F007_EVENTS_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    published = schema["$defs"]["assetPublished"]
    required = set(published["required"])
    assert "processing_plan_id" in required
    assert "catalog_ref" in required
    assert published["properties"]["event_type"]["const"] == "layer1.asset.published"
