# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_required_capability_loss_is_non_plan_but_auto_optional_loss_warns(request_factory) -> None:
    planner = build_retrieval_planner()
    required = planner.plan(request_factory(capability_state="NOT_READY"))
    assert required.status == "UNSUPPORTED_CAPABILITY" and required.plan is None
    auto = planner.plan(
        request_factory(
            query_kind="RELEVANT_TEXT",
            requested_mode="AUTO",
            evidence_requirement="DISCOVERY_ONLY",
            anchor_kind=None,
            capabilities=("LEXICAL",),
        )
    )
    assert auto.status == "PLANNED"
    assert "L4-M02-AUTO-DENSE-OMITTED" in auto.plan.warning_obligations
