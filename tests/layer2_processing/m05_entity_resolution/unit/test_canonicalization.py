from datetime import UTC, datetime

import pytest

from data_platform.layer2_processing.m05_entity_resolution.domain import (
    canonical_json,
    canonical_pair,
    digest,
    round_half_even,
)


def test_canonical_json_ids_pairs_and_half_even_are_stable() -> None:
    assert (
        canonical_json({"b": 2, "a": datetime(2026, 1, 1, tzinfo=UTC)})
        == '{"a":"2026-01-01T00:00:00Z","b":2}'
    )
    assert digest("a", {"x": 1}) != digest("b", {"x": 1})
    assert canonical_pair("b", "a") == ("a", "b")
    assert [round_half_even(value, 2) for value in (1, 3, 5, -3)] == [0, 2, 2, -2]
    with pytest.raises(TypeError):
        canonical_json(1.2)
    with pytest.raises(ValueError):
        canonical_pair("a", "a")
    with pytest.raises(ValueError):
        round_half_even(1, 0)
