from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.completeness import (
    Completeness,
    decide_completeness,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.lineage import (
    VerifiedLineageEdge,
    VerifiedLineageNode,
    validate_graph,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.references import (
    ExactReference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import VersionRef

SHA = "a" * 64


def _ref(kind: str, public_id: str) -> ExactReference:
    return ExactReference(kind, public_id, 1, SHA)


def test_ac05_node_evidence_cannot_substitute_relation_evidence() -> None:
    decision = decide_completeness("GRAPH_RELATION", ("MEMBERSHIP", "NODE_EVIDENCE"))
    assert decision.completeness is Completeness.MISSING
    assert decision.missing_link_codes == ("RELATION_EVIDENCE",)
    assert decision.m07_instruction == "DO_NOT_SUPPORT_ASSERTION"


def test_ac06_broken_required_edge_keeps_safe_graph_but_blocks_assertion() -> None:
    left, right = _ref("GRAPH_NODE", "left"), _ref("GRAPH_NODE", "right")
    producer = VersionRef("producer", 1, SHA)
    nodes = (
        VerifiedLineageNode(left, producer, "org-a", "scope-a", "manifest-a"),
        VerifiedLineageNode(right, producer, "org-a", "scope-a", "manifest-a"),
    )
    edge = VerifiedLineageEdge(
        "edge-1", "RELATES", left, right, SHA, state="BROKEN", missing_reason="EVIDENCE_MISSING"
    )
    validate_graph(
        nodes,
        (edge,),
        organization_id="org-a",
        scope_key="scope-a",
        manifest_id="manifest-a",
        max_edges=1,
    )
    decision = decide_completeness(
        "GRAPH_RELATION", ("MEMBERSHIP",), required_broken=("RELATION_EVIDENCE",)
    )
    assert decision.m07_instruction == "DO_NOT_SUPPORT_ASSERTION"


def test_ac07_optional_gap_is_partial_and_named() -> None:
    decision = decide_completeness(
        "PDF_CITATION",
        ("ARTIFACT", "MEMBERSHIP", "SOURCE_REFERENCE", "LOCATOR"),
        optional_missing=("L1_REFERENCE",),
    )
    assert decision.completeness is Completeness.PARTIAL
    assert decision.missing_link_codes == ("L1_REFERENCE",)
    assert decision.m07_instruction == "USE_PARTIAL_TRACE"


def test_orphan_edge_is_rejected() -> None:
    left, right = _ref("GRAPH_NODE", "left"), _ref("GRAPH_NODE", "right")
    node = VerifiedLineageNode(
        left, VersionRef("producer", 1, SHA), "org-a", "scope-a", "manifest-a"
    )
    edge = VerifiedLineageEdge("edge-1", "RELATES", left, right, SHA)
    with pytest.raises(ValueError, match="orphan"):
        validate_graph(
            (node,),
            (edge,),
            organization_id="org-a",
            scope_key="scope-a",
            manifest_id="manifest-a",
            max_edges=1,
        )
