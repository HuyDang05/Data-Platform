"""Reviewed F005 v5 contract, task-v3, and AnnotationProposal evidence."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from scripts.verify_contracts import (
    F004_REVIEWED_QUEUE_SCHEMA,
    F005_PROPOSAL_SCHEMA,
    F005_REVIEWED_OPENAPI,
    F005_REVIEWED_QUEUE_SCHEMA,
    verify_reviewed_f005_contracts,
)


@pytest.mark.contract
def test_f005_openapi_task_v3_and_proposal_are_valid() -> None:
    report = verify_reviewed_f005_contracts()

    assert report.openapi_operations == 4
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.queue_examples >= 1
    assert report.queue_v1_compatible is True
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f005_contract_is_v5_only_without_raw_samples_or_verified() -> None:
    document = yaml.safe_load(F005_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    assert paths and all(path.startswith("/api/v5/") for path in paths)
    claim = document["components"]["schemas"]["SemanticClaim"]
    assert "VERIFIED" not in claim["properties"]["verification_status"]["enum"]
    task = json.loads(F005_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))
    assert "content" not in task["properties"]
    assert "sample" not in task["properties"]
    assert task["additionalProperties"] is False
    v2 = json.loads(F004_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))
    assert v2 != task


@pytest.mark.contract
def test_annotation_proposal_schema_rejects_verified_claims() -> None:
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
