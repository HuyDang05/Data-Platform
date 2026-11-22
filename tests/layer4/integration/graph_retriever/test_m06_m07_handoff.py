"""Graph evidence handoff preserves exact identities and makes gaps explicit."""

import pytest
from tests.layer4.graph_retriever_support import path

from data_platform.layer4.graph_retriever.domain.candidates import candidate_from_path


@pytest.mark.integration
def test_handoff_has_no_invented_citation_inverse_or_confidence() -> None:
    candidate = candidate_from_path(path(reverse=True))
    edge = candidate.edges[0]
    assert edge.edge.source_stable_id == "customer-1"
    assert edge.edge.target_stable_id == "order-1"
    assert edge.traversal_orientation.value == "REVERSE"
    assert edge.edge.evidence_reference_ids == ()
    assert candidate.evidence_completeness.value == "EDGE_POINTER_MISSING"
    assert not hasattr(candidate, "confidence")
