"""Bounded local topology validation benchmark; not a real-serving claim."""

import time

import pytest

from data_platform.layer4_access.m05_graph_retriever.domain.candidates import candidate_from_path
from tests.layer4_access.support.graph_retriever_support import path


@pytest.mark.performance
def test_one_hundred_local_paths_validate_within_generous_bound() -> None:
    values = tuple(path() for _ in range(100))
    started = time.perf_counter()
    candidates = tuple(candidate_from_path(value) for value in values)
    elapsed_ms = (time.perf_counter() - started) * 1000
    assert len(candidates) == 100
    assert elapsed_ms < 500
