import pytest

from data_platform.layer3_storage.m03_knowledge_graph.domain.integrity import (
    ReplayDecision,
    canonical_json,
    classify_replay,
    graph_root,
)


@pytest.mark.unit
def test_canonical_root_and_replay_conflict_are_deterministic() -> None:
    assert canonical_json({"b": 2, "a": 1}) == b'{"a":1,"b":2}'
    assert graph_root({"a": 1, "b": 2}) == graph_root({"b": 2, "a": 1})
    assert classify_replay(None, "a") == ReplayDecision.INSERT
    assert classify_replay("a", "a") == ReplayDecision.UNCHANGED
    assert classify_replay("a", "b") == ReplayDecision.CONFLICT
    with pytest.raises(ValueError):
        canonical_json({"bad": float("nan")})
