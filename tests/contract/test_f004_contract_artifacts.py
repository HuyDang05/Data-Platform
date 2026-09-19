"""Reviewed F004 v4 contract, task-v2, and ContextPackage evidence."""

from __future__ import annotations

import json

import pytest
import yaml
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError
from scripts.verify_contracts import (
    F003_REVIEWED_QUEUE_SCHEMA,
    F004_CONTEXT_PACKAGE_SCHEMA,
    F004_REVIEWED_OPENAPI,
    F004_REVIEWED_QUEUE_SCHEMA,
    verify_reviewed_f004_contracts,
)


@pytest.mark.contract
def test_f004_openapi_task_v2_and_context_package_are_valid() -> None:
    report = verify_reviewed_f004_contracts()

    assert report.openapi_operations == 5
    assert report.openapi_schemas > 0
    assert report.local_references > 0
    assert report.queue_examples >= 1
    assert report.queue_v1_compatible is True
    assert report.versioned_http_surfaces is True


@pytest.mark.contract
def test_f004_contract_is_v4_only_without_classification_or_file_bytes() -> None:
    document = yaml.safe_load(F004_REVIEWED_OPENAPI.read_text(encoding="utf-8"))
    paths = document["paths"]
    assert paths and all(path.startswith("/api/v4/") for path in paths)
    rendered = json.dumps(document)
    assert "classification" not in rendered.lower() or "MUST NOT include classification" in rendered
    assert "domain" not in document["components"]["schemas"]["ContextPackage"]["properties"]
    task = json.loads(F004_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))
    assert "content" not in task["properties"]
    assert task["additionalProperties"] is False
    v1 = json.loads(F003_REVIEWED_QUEUE_SCHEMA.read_text(encoding="utf-8"))
    assert v1 != task


@pytest.mark.contract
def test_context_package_schema_rejects_classification_fields() -> None:
    schema = json.loads(F004_CONTEXT_PACKAGE_SCHEMA.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    valid = {
        "schema_version": "4.0",
        "producer": "data-platform-api",
        "context_package_id": "11111111-1111-4111-8111-111111111111",
        "retrieval_id": "11111111-1111-4111-8111-111111111112",
        "tenant_id": "local-demo",
        "target_asset_id": "11111111-1111-4111-8111-111111111113",
        "target_asset_version": 1,
        "query_fingerprint": "a" * 64,
        "original_terms": ["ma_nv"],
        "derived_terms": ["ma_nv"],
        "expanded_terms": [{"term": "ma_nv", "origin": "USER"}],
        "retrieval_policy_version": "retrieval-policy-f004-v1",
        "retrieval_method": "LEXICAL_ONLY",
        "result_status": "NO_RESULT",
        "evidence": [],
        "access_filtered_count": 0,
        "warnings": ["SEMANTIC_INDEX_UNAVAILABLE"],
        "created_at": "2026-09-19T00:00:00Z",
    }
    validator.validate(valid)
    invalid = dict(valid)
    invalid["classification"] = {"domain": "HR"}
    with pytest.raises(ValidationError):
        validator.validate(invalid)
