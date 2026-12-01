# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_ambiguous_identity_is_typed_and_safe(request_factory) -> None:
    request = request_factory(
        query_kind="AMBIGUOUS_IDENTITY", requested_mode="AUTO", anchor_kind=None
    )
    decision = build_retrieval_planner().plan(request)
    assert decision.status == "NEEDS_DISAMBIGUATION"
    assert decision.owner_category == "L4_M02"
    assert decision.retryability == "NOT_RETRYABLE"
    assert decision.plan is None
    assert decision.safe_diagnostics == {"detail_code": "L4-M02-QUERY-AMBIGUOUS"}


def test_unavailable_dependency_maps_owner_and_retryability(request_factory) -> None:
    request = request_factory(capability_state="NOT_READY")
    decision = build_retrieval_planner().plan(request)
    assert decision.status == "UNSUPPORTED_CAPABILITY"
    assert decision.owner_category == "L3_M01"
    assert decision.retryability == "RETRY_AFTER_DEPENDENCY_READY"
