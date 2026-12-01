# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_typed_relationship_is_structured_then_graph(request_factory) -> None:
    request = request_factory(
        query_kind="TYPED_RELATIONSHIP",
        requested_mode="GRAPH",
        evidence_requirement="PATH_REQUIRED",
        anchor_kind="CUSTOMER",
        capabilities=("CURATED", "GRAPH"),
        entity_types=("ORDER", "TICKET_COMPLAINT"),
    )
    decision = build_retrieval_planner(current_graph_token_compatible=True).plan(request)
    assert [step.modality for step in decision.plan.steps] == ["STRUCTURED", "GRAPH"]
    assert decision.plan.steps[1].depends_on == (decision.plan.steps[0].step_id,)


def test_document_mention_to_order_is_explicitly_unsupported(request_factory) -> None:
    request = request_factory(
        query_kind="TYPED_RELATIONSHIP",
        requested_mode="GRAPH",
        evidence_requirement="PATH_REQUIRED",
        anchor_kind="ORDER",
        capabilities=("CURATED", "GRAPH"),
        entity_types=("DOCUMENT_MENTION",),
    )
    decision = build_retrieval_planner(current_graph_token_compatible=True).plan(request)
    assert decision.status == "UNSUPPORTED_RELATION_PATH" and decision.plan is None
