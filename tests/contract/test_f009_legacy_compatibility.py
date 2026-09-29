"""F009 must not invent /api/v9 or overlap F001 sources / F007 / F008 intake task."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
import yaml

from data_platform.layer2.contracts.v1.run import Layer2IntakeTaskV1

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.contract
def test_f008_intake_task_schema_remains_intake_published_asset() -> None:
    task = json.loads(
        (
            ROOT
            / "specs/009-layer2-intake-bootstrap/contracts/layer2-intake-task.schema.json"
        ).read_text(encoding="utf-8")
    )
    assert task["properties"]["operation"]["const"] == "intake_published_asset"
    assert task["properties"]["schema_version"]["const"] == "1.0"


@pytest.mark.contract
def test_f001_sources_and_v7_have_no_v9_or_structured_task_overlap() -> None:
    f001 = yaml.safe_load(
        (ROOT / "specs/002-register-postgresql-source/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    f007 = yaml.safe_load(
        (ROOT / "specs/008-publish-catalog-handoff/contracts/openapi.yaml").read_text(
            encoding="utf-8"
        )
    )
    f009 = yaml.safe_load(
        (
            ROOT / "specs/010-postgresql-extraction-quality/contracts/openapi.yaml"
        ).read_text(encoding="utf-8")
    )
    assert all(path.startswith("/api/v1/") for path in f001["paths"])
    assert not any("/layer2/" in path for path in f001["paths"])
    assert all(path.startswith("/api/v7/") for path in f007["paths"])
    assert not any(path.startswith("/api/v9") for path in f009["paths"])
    assert set(f001["paths"]).isdisjoint(set(f009["paths"]))
    assert set(f007["paths"]).isdisjoint(set(f009["paths"]))


@pytest.mark.contract
def test_intake_task_model_still_validates_f008_shape() -> None:
    payload = {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "intake_published_asset",
        "tenant_id": "local-demo",
        "correlation_id": "11111111-1111-4111-8111-111111111111",
        "published_at": "2026-09-28T00:00:00Z",
        "event": {
            "event_id": "11111111-1111-4111-8111-111111111112",
            "event_type": "layer1.asset.published",
            "schema_version": "1.0",
            "occurred_at": "2026-09-28T00:00:00Z",
            "correlation_id": "11111111-1111-4111-8111-111111111111",
            "producer": "data-platform-api",
            "tenant_id": "local-demo",
            "asset_id": "11111111-1111-4111-8111-111111111113",
            "asset_version": 1,
            "trust_state": "VERIFIED",
            "catalog_ref": "CRM.public.customer",
            "processing_plan_id": "11111111-1111-4111-8111-111111111114",
            "processing_plan_version": 1,
        },
    }
    Layer2IntakeTaskV1.model_validate(payload)
