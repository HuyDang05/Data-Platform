import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError


def test_review_oracle_is_exact_version_bound_and_explicitly_non_published() -> None:
    root = Path("specs/010-entity-resolution-linkage/contracts")
    schema = json.loads((root / "review-outcome-input-v1.schema.json").read_text("utf-8"))
    payload = {
        "message_type": "REVIEWED_ENTITY_DECISION",
        "schema_version": "1.0",
        "organization_id": "org-a",
        "review_outcome_id": "review-1",
        "outcome": "APPROVE_LINK",
        "candidate_id": "a" * 64,
        "candidate_version": 1,
        "candidate_checksum": "b" * 64,
        "ordered_member_version_ids": ["c" * 64, "d" * 64],
        "feature_vector_checksum": "e" * 64,
        "conflict_policy_checksum": "f" * 64,
        "threshold_policy_checksum": "1" * 64,
        "reviewed_at": "2026-10-28T00:00:00Z",
        "reviewer_reference": "reviewer-opaque",
        "outcome_checksum": "2" * 64,
    }
    validator = Draft202012Validator(schema)
    validator.validate(payload)
    for field in (
        "candidate_checksum",
        "feature_vector_checksum",
        "conflict_policy_checksum",
        "threshold_policy_checksum",
    ):
        stale = {**payload, field: "stale"}
        with pytest.raises(ValidationError):
            validator.validate(stale)
    assert "not an M08-published contract" in schema["description"]
