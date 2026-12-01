# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_too_short_deadline_returns_zero_plan(request_factory) -> None:
    request = request_factory(deadline_ms=1)
    decision = build_retrieval_planner().plan(request)
    assert decision.status == "BUDGET_UNSATISFIABLE"
    assert decision.plan is None


def test_denied_client_filter_is_removed_before_plan(request_factory) -> None:
    request = request_factory(authorized_sources=("allowed",), client_sources=("allowed", "denied"))
    decision = build_retrieval_planner().plan(request)
    assert decision.plan.steps[0].effective_filters.source_ids == ("allowed",)


def test_adapter_failure_is_returned_as_zero_plan(request_factory) -> None:
    request = request_factory()
    broken = request.snapshot_bindings[0].model_copy(update={"head_token": None})
    decision = build_retrieval_planner().plan(
        request.model_copy(update={"snapshot_bindings": (broken,)})
    )
    assert decision.status == "SNAPSHOT_UNUSABLE"
    assert decision.plan is None
