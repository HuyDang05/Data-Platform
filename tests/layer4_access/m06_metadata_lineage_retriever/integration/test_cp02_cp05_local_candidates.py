from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.completeness import (
    Completeness,
    decide_completeness,
)


@pytest.mark.integration
def test_cp02_pdf_candidate_preserves_complete_m07_instruction() -> None:
    decision = decide_completeness(
        "PDF_CITATION",
        ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE", "LOCATOR"),
    )
    assert decision.completeness is Completeness.COMPLETE
    assert decision.m07_instruction == "USE_COMPLETE_SUPPORT"
    assert not decision.missing_link_codes


@pytest.mark.integration
def test_cp05_graph_relation_never_uses_node_evidence_as_edge_evidence() -> None:
    decision = decide_completeness(
        "GRAPH_RELATION",
        ("MEMBERSHIP", "NODE_EVIDENCE"),
    )
    assert decision.completeness is Completeness.MISSING
    assert decision.missing_link_codes == ("RELATION_EVIDENCE",)
    assert decision.m07_instruction == "DO_NOT_SUPPORT_ASSERTION"


@pytest.mark.integration
def test_optional_gap_remains_partial_and_named() -> None:
    decision = decide_completeness(
        "PDF_CITATION",
        ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE", "LOCATOR"),
        optional_missing=("L1_REFERENCE",),
    )
    assert decision.completeness is Completeness.PARTIAL
    assert decision.missing_link_codes == ("L1_REFERENCE",)
    assert decision.m07_instruction == "USE_PARTIAL_TRACE"
