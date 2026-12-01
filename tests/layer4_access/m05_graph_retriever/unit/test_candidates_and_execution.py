"""Candidate identity, evidence state, dedupe and terminal coherence."""

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.candidates import (
    candidate_from_path,
    deduplicate,
)
from data_platform.layer4_access.m05_graph_retriever.domain.execution import (
    ResultStatus,
    RetrievalResult,
)
from data_platform.layer4_access.m05_graph_retriever.domain.values import EvidenceCompleteness
from tests.layer4_access.support.graph_retriever_support import path


@pytest.mark.unit
def test_candidate_identity_is_deterministic_and_deduplicated() -> None:
    first = candidate_from_path(path())
    second = candidate_from_path(path())
    assert first.candidate_id == second.candidate_id
    assert deduplicate((first, second)) == (first,)
    assert first.evidence_completeness is EvidenceCompleteness.EDGE_POINTER_MISSING


@pytest.mark.unit
def test_execution_terminal_states_are_coherent() -> None:
    candidate = candidate_from_path(path(edge_evidence=True))
    assert RetrievalResult(ResultStatus.SUCCEEDED, "READY", (candidate,), 1, 1).candidates
    assert RetrievalResult(ResultStatus.NO_MATCH, "READY", attempt_count=1, graph_call_count=1)
    with pytest.raises(ValueError):
        RetrievalResult(ResultStatus.SUCCEEDED, "READY", attempt_count=1, graph_call_count=1)
