import json
from pathlib import Path

from data_platform.layer4_access.m02_retrieval_planner.public.v1 import (
    PlanningDecisionV1,
    PlanningRequestV1,
)


def test_locked_contract_ids_and_examples_have_not_drifted() -> None:
    assert (
        PlanningRequestV1.model_fields["contract"].default
        == "data-platform.l4.m02.planning-request.v1"
    )
    assert (
        PlanningDecisionV1.model_fields["contract"].default
        == "data-platform.l4.m02.planning-decision.v1"
    )
    for path in Path("specs/l4-m02-retrieval-planner/contracts/examples").glob("*.json"):
        PlanningDecisionV1.model_validate(json.loads(path.read_text(encoding="utf-8")))
