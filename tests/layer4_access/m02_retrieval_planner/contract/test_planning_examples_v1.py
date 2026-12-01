from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m02_retrieval_planner.public.v1 import PlanningDecisionV1

ROOT = Path(__file__).resolve().parents[4]
EXAMPLES = ROOT / "specs" / "l4-m02-retrieval-planner" / "contracts" / "examples"


@pytest.mark.contract
def test_all_examples_have_stable_owner_prefixed_codes() -> None:
    values = [
        json.loads(path.read_text(encoding="utf-8")) for path in sorted(EXAMPLES.glob("*.json"))
    ]
    assert len(values) == 3
    assert all(item["reason_code"].startswith("L4-M02-") for item in values)
    assert any(item["status"] == "UNSUPPORTED_RELATION_PATH" for item in values)
    assert any(
        "L4-M02-AUTO-DENSE-OMITTED" in (item.get("plan") or {}).get("warning_obligations", [])
        for item in values
    )


@pytest.mark.contract
def test_only_planned_decision_can_carry_plan() -> None:
    value = json.loads((EXAMPLES / "unsupported-order-mention-v1.json").read_text(encoding="utf-8"))
    value["plan"] = json.loads(
        (EXAMPLES / "planned-exact-order-v1.json").read_text(encoding="utf-8")
    )["plan"]
    with pytest.raises(ValidationError):
        PlanningDecisionV1.model_validate(value)
