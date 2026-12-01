# ruff: noqa: ANN001

from data_platform.layer4_access import build_retrieval_planner


def test_lineage_uses_exact_reference_and_bounded_fan_out(request_factory) -> None:
    request = request_factory(
        query_kind="PROVENANCE",
        requested_mode="LINEAGE",
        evidence_requirement="SOURCE_REQUIRED",
        capabilities=("LINEAGE",),
    )
    step = build_retrieval_planner().plan(request).plan.steps[0]
    assert step.input_anchor_id == "entity-001"
    assert step.input_anchor_id != "invoice.pdf"
    assert step.limits.fan_out == 20 and step.limits.lineage_max_edges == 12
