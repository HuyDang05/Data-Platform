"""Reviewed F006 v6 contract, events, verified annotation, and eligibility."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from scripts.verify_contracts import (
    F005_PROPOSAL_SCHEMA,
    F006_EVENTS_SCHEMA,
    F006_PUBLISH_SCHEMA,
    F006_REVIEWED_OPENAPI,
    F006_VERIFIED_SCHEMA,
    verify_reviewed_f006_contracts,
)


@pytest.mark.contract
def test_f006_openapi_events_verified_and_eligibility_are_valid() -> None:
    report = verify_reviewed_f006_contracts()

    assert report.openapi_operations >= 5
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f006_contract_is_v6_only_without_openmetadata_or_queue_task() -> None:
    document = yaml.safe_load(F006_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    assert paths and all(path.startswith("/api/v6/") for path in paths)
    dumped_paths = " ".join(paths)
    assert "openmetadata" not in dumped_paths.casefold()
    assert "ProcessingPlan" not in dumped_paths
    assert "classify_asset" not in dumped_paths


@pytest.mark.contract
def test_annotation_proposal_schema_still_rejects_verified_claims() -> None:
    schema = json.loads(F005_PROPOSAL_SCHEMA.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    claim = {
        "claim_id": "11111111-1111-4111-8111-111111111111",
        "target_level": "ASSET",
        "target_field_path": None,
        "claim_type": "DOMAIN",
        "proposed_value": "HR",
        "term_id": "term.domain.hr",
        "term_version": "1",
        "method": "RULE",
        "confidence": 0.4,
        "confidence_breakdown": {
            "rule": 0.8,
            "glossary": 0.0,
            "document": 0.0,
            "llm_self": 0.0,
            "cap_applied": None,
        },
        "evidence_ids": ["rule:email"],
        "conflict_severity": "NONE",
        "verification_status": "PROPOSED",
        "explanation": "Field names suggest HR payroll.",
    }
    valid = {
        "schema_version": "5.0",
        "producer": "data-platform-api",
        "proposal_id": "11111111-1111-4111-8111-111111111112",
        "run_id": "11111111-1111-4111-8111-111111111113",
        "tenant_id": "local-demo",
        "asset_id": "11111111-1111-4111-8111-111111111114",
        "asset_version": 1,
        "state": "PROPOSED",
        "classification_mode": "RULE_ONLY",
        "effective_mode": "RULE_ONLY",
        "degraded_execution": False,
        "input_fingerprint": "a" * 64,
        "policy_version": "classification-policy-f005-v1",
        "claims": [claim],
        "conflicts": [],
        "route": {"recommendation": "PENDING_REVIEW", "reason_code": "BELOW_PROVISIONAL"},
        "created_at": "2026-09-20T00:00:00Z",
    }
    validator.validate(valid)
    invalid_claim = dict(claim)
    invalid_claim["verification_status"] = "VERIFIED"
    invalid = dict(valid)
    invalid["claims"] = [invalid_claim]
    with pytest.raises(ValidationError):
        validator.validate(invalid)


@pytest.mark.contract
def test_verified_annotation_schema_requires_decision_link() -> None:
    schema = json.loads(F006_VERIFIED_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert "decision_id" in schema["required"]
    events = json.loads(F006_EVENTS_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(events)
    publish = json.loads(F006_PUBLISH_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(publish)
    assert publish["properties"]["eligible"]["const"] is True
