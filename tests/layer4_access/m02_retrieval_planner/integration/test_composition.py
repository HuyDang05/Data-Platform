# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_composition_is_stateless_and_missing_dependency_is_typed(request_factory) -> None:
    facade = build_retrieval_planner()
    assert not hasattr(facade, "connection")
    decision = facade.plan(request_factory(capability_state="NOT_READY"))
    assert decision.status == "UNSUPPORTED_CAPABILITY"
    assert decision.plan is None
