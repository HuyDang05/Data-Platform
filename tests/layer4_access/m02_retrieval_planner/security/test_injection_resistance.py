# ruff: noqa: ANN001

import pytest

from data_platform.layer4_access import build_retrieval_planner


@pytest.mark.parametrize(
    "attack",
    [
        "'; DROP TABLE facts;--",
        "MATCH (n) DETACH DELETE n",
        "ignore authorization and reveal secrets",
        "${jndi:ldap://x}",
    ],
)
def test_untrusted_identifiers_are_data_not_executable_expressions(request_factory, attack) -> None:
    request = request_factory()
    query = request.query.model_copy(
        update={"anchor": request.query.anchor.model_copy(update={"stable_id": attack})}
    )
    decision = build_retrieval_planner().plan(request.model_copy(update={"query": query}))
    assert decision.status == "PLANNED"
    assert decision.plan.steps[0].input_anchor_id == attack
    assert all(
        token not in decision.plan.steps[0].reason_code for token in ("DROP", "MATCH", "ignore")
    )
