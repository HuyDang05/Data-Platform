# ruff: noqa: ANN001

import pytest

from data_platform.layer4_access import build_retrieval_planner


@pytest.mark.parametrize(
    ("kind", "mode", "evidence", "anchor", "caps", "expected"),
    [
        ("EXACT_ENTITY", "STRUCTURED", "FACT_ONLY", "ORDER", ("CURATED",), ["STRUCTURED"]),
        ("PROVENANCE", "LINEAGE", "SOURCE_REQUIRED", "ORDER", ("LINEAGE",), ["LINEAGE"]),
        (
            "RELEVANT_TEXT",
            "AUTO",
            "DISCOVERY_ONLY",
            None,
            ("LEXICAL", "DENSE"),
            ["LEXICAL", "DENSE"],
        ),
        (
            "TYPED_RELATIONSHIP",
            "GRAPH",
            "PATH_REQUIRED",
            "CUSTOMER",
            ("CURATED", "GRAPH"),
            ["STRUCTURED", "GRAPH"],
        ),
    ],
)
def test_routes_are_closed_and_ordered(
    request_factory, kind, mode, evidence, anchor, caps, expected
) -> None:
    request = request_factory(
        query_kind=kind,
        requested_mode=mode,
        evidence_requirement=evidence,
        anchor_kind=anchor,
        capabilities=caps,
    )
    decision = build_retrieval_planner(current_graph_token_compatible=True).plan(request)
    assert [step.modality for step in decision.plan.steps] == expected
