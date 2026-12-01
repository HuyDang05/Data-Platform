# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_ac01_exact_order_and_ac03_ambiguous_customer(request_factory) -> None:
    planner = build_retrieval_planner()
    exact = planner.plan(request_factory())
    assert exact.status == "PLANNED"
    assert [(s.modality, s.necessity) for s in exact.plan.steps] == [("STRUCTURED", "REQUIRED")]
    ambiguous = planner.plan(
        request_factory(query_kind="AMBIGUOUS_IDENTITY", requested_mode="AUTO", anchor_kind=None)
    )
    assert ambiguous.status == "NEEDS_DISAMBIGUATION" and ambiguous.plan is None
