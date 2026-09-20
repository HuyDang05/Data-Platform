"""Proposal contract: state PROPOSED|BLOCKED, closed route enum, no human-decision fields."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.domain.routing import ALLOWED_ROUTES

SCHEMA_PATH = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "006-semantic-metadata-classification"
    / "contracts"
    / "annotation-proposal.schema.json"
)
_HUMAN_FIELDS = (
    "assignee",
    "reviewer",
    "review_decision",
    "approved_by",
    "approval",
    "ReviewTask",
    "human_decision",
    "sla",
)


@pytest.mark.contract
def test_proposal_state_and_route_enums_are_closed() -> None:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["properties"]["state"]["enum"] == ["PROPOSED", "BLOCKED"]
    assert "VERIFIED" not in schema["properties"]["state"]["enum"]
    route_enum = schema["properties"]["route"]["properties"]["recommendation"]["enum"]
    assert set(route_enum) == ALLOWED_ROUTES
    assert "REJECTED_PROPOSAL" not in route_enum
    verification = schema["$defs"]["semanticClaim"]["properties"]["verification_status"]["enum"]
    assert "VERIFIED" not in verification
    assert schema.get("additionalProperties") is False
    for field in _HUMAN_FIELDS:
        assert field not in schema["properties"]
        assert field not in schema["$defs"]["semanticClaim"]["properties"]


@pytest.mark.contract
def test_task_v3_has_no_human_decision_fields() -> None:
    dumped = Layer1OperationTaskV3.model_json_schema()
    properties = dumped["properties"]
    for field in _HUMAN_FIELDS:
        assert field not in properties
    assert "VERIFIED" not in str(dumped)
