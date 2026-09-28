"""Reviewed F008 Layer 2 OpenAPI, published event, plan view, and intake task."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator
from scripts.verify_contracts import (
    F007_EVENTS_SCHEMA,
    F008_EVENTS_SCHEMA,
    F008_PLAN_VIEW_SCHEMA,
    F008_REVIEWED_OPENAPI,
    F008_TASK_SCHEMA,
    verify_reviewed_f008_contracts,
)


@pytest.mark.contract
def test_f008_openapi_event_plan_view_and_task_are_valid() -> None:
    report = verify_reviewed_f008_contracts()

    assert report.openapi_operations >= 1
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f008_http_is_layer2_v1_only() -> None:
    document = yaml.safe_load(F008_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    assert paths and all(path.startswith("/api/v1/layer2/") for path in paths)
    dumped = " ".join(paths)
    assert "/runs/{run_id}" in dumped
    assert ":publish" not in dumped


@pytest.mark.contract
def test_published_event_matches_f007_and_forbids_plan_fingerprint() -> None:
    f008 = json.loads(F008_EVENTS_SCHEMA.read_text(encoding="utf-8"))
    f007 = json.loads(F007_EVENTS_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(f008)
    published = f008["properties"]
    f007_published = f007["$defs"]["assetPublished"]["properties"]
    assert "plan_fingerprint" not in published
    assert "plan_fingerprint" not in f007_published
    assert published["event_type"]["const"] == "layer1.asset.published"
    assert set(f008["required"]) == set(f007["$defs"]["assetPublished"]["required"])


@pytest.mark.contract
def test_plan_view_and_intake_task_are_v1() -> None:
    plan = json.loads(F008_PLAN_VIEW_SCHEMA.read_text(encoding="utf-8"))
    task = json.loads(F008_TASK_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(plan)
    Draft202012Validator.check_schema(task)
    assert plan["properties"]["schema_version"]["const"] == "1.0"
    assert "plan_fingerprint" in plan["properties"]
    assert task["properties"]["operation"]["const"] == "intake_published_asset"
    assert task["properties"]["schema_version"]["const"] == "1.0"
    assert "plan_fingerprint" not in task["$defs"]["assetPublished"]["properties"]
