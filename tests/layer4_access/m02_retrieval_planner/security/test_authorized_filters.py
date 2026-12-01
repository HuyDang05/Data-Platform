# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_denied_source_never_reaches_effective_filters(request_factory) -> None:
    request = request_factory(authorized_sources=("allowed",), client_sources=("allowed", "DENIED"))
    decision = build_retrieval_planner().plan(request)
    payload = decision.model_dump_json()
    assert '"DENIED"' not in payload
    assert decision.plan.steps[0].effective_filters.source_ids == ("allowed",)
