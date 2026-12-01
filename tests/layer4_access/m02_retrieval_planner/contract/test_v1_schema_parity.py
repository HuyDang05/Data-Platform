from __future__ import annotations

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from data_platform.layer4_access.m02_retrieval_planner.public.v1 import (
    PlanningDecisionV1,
    PlanningRequestV1,
)

ROOT = Path(__file__).resolve().parents[4]
CONTRACTS = ROOT / "specs" / "l4-m02-retrieval-planner" / "contracts"


@pytest.mark.contract
def test_design_schemas_are_draft_2020_12() -> None:
    for path in sorted(CONTRACTS.glob("*.schema.json")):
        Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


@pytest.mark.contract
def test_examples_validate_with_schema_and_public_dto() -> None:
    schema = json.loads(
        (CONTRACTS / "planning-decision-v1.schema.json").read_text(encoding="utf-8")
    )
    validator = Draft202012Validator(schema)
    for path in sorted((CONTRACTS / "examples").glob("*.json")):
        value = json.loads(path.read_text(encoding="utf-8"))
        validator.validate(value)
        PlanningDecisionV1.model_validate(value)


@pytest.mark.contract
def test_contracts_reject_unknown_fields_and_versions() -> None:
    with pytest.raises(ValidationError):
        PlanningDecisionV1.model_validate(
            {
                "contract": "data-platform.l4.m02.planning-decision.v1",
                "schema_version": "2.0",
                "request_id": "r",
                "correlation_id": "c",
                "status": "NEEDS_DISAMBIGUATION",
                "reason_code": "L4-M02-QUERY-AMBIGUOUS",
                "owner_category": "L4_M02",
                "retryability": "NOT_RETRYABLE",
                "safe_diagnostics": {},
                "plan": None,
            }
        )
    with pytest.raises(ValidationError):
        PlanningRequestV1.model_validate({"unexpected": True})
