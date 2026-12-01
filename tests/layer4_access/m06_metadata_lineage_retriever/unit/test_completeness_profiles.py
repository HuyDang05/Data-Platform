from __future__ import annotations

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.completeness import (
    Completeness,
    decide_completeness,
)


def test_pdf_complete_requires_exact_mandatory_links() -> None:
    decision = decide_completeness(
        "PDF_CITATION",
        ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE", "LOCATOR"),
    )
    assert decision.completeness is Completeness.COMPLETE
    assert decision.m07_instruction == "USE_COMPLETE_SUPPORT"


def test_optional_gap_is_partial_and_named() -> None:
    decision = decide_completeness(
        "MONGO_RECORD",
        ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE"),
        optional_missing=("PROVIDER_CHECKSUM",),
    )
    assert decision.completeness is Completeness.PARTIAL
    assert decision.missing_link_codes == ("PROVIDER_CHECKSUM",)


def test_relation_node_evidence_cannot_replace_edge_evidence() -> None:
    decision = decide_completeness("GRAPH_RELATION", ("MEMBERSHIP", "NODE_EVIDENCE"))
    assert decision.completeness is Completeness.MISSING
    assert decision.missing_link_codes == ("RELATION_EVIDENCE",)
    assert decision.m07_instruction == "DO_NOT_SUPPORT_ASSERTION"


def test_broken_required_link_remains_missing_even_when_named_verified() -> None:
    decision = decide_completeness(
        "SEMANTIC_FACT",
        ("ARTIFACT", "MEMBERSHIP", "EVIDENCE_ROOT", "ACCEPTED"),
        required_broken=("EVIDENCE_ROOT",),
    )
    assert decision.completeness is Completeness.MISSING
