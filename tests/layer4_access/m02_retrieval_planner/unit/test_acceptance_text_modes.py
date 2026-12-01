# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_auto_warns_when_dense_is_absent(request_factory) -> None:
    request = request_factory(
        query_kind="RELEVANT_TEXT",
        requested_mode="AUTO",
        evidence_requirement="DISCOVERY_ONLY",
        anchor_kind=None,
        capabilities=("LEXICAL",),
    )
    decision = build_retrieval_planner().plan(request)
    assert [step.modality for step in decision.plan.steps] == ["LEXICAL"]
    assert decision.plan.warning_obligations == ("L4-M02-AUTO-DENSE-OMITTED",)


def test_explicit_dense_never_degrades_to_lexical(request_factory) -> None:
    request = request_factory(
        query_kind="RELEVANT_TEXT",
        requested_mode="DENSE",
        evidence_requirement="DISCOVERY_ONLY",
        anchor_kind=None,
        capabilities=("LEXICAL",),
    )
    decision = build_retrieval_planner().plan(request)
    assert decision.status == "UNSUPPORTED_CAPABILITY" and decision.plan is None
