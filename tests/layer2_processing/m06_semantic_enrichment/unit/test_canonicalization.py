from datetime import UTC, datetime
from decimal import Decimal

import pytest

from data_platform.layer2_processing.m06_semantic_enrichment.domain.canonicalization import (
    canonical_json,
    collection_root,
    digest,
)


def test_canonicalization_is_sorted_exact_and_time_normalized() -> None:
    left = {
        "decimal": Decimal("1.20"),
        "time": datetime(2026, 11, 5, 7, tzinfo=UTC),
        "set": {"b", "a"},
    }
    right = {"set": {"a", "b"}, "time": left["time"], "decimal": Decimal("1.20")}
    assert canonical_json(left) == canonical_json(right)
    assert digest("artifact", left) == digest("artifact", right)
    assert '"decimal":"1.20"' in canonical_json(left)
    assert "2026-11-05T07:00:00Z" in canonical_json(left)


def test_canonicalization_rejects_float_and_roots_bind_kind_count_order() -> None:
    with pytest.raises(TypeError):
        canonical_json({"score": 0.1})
    first = collection_root("artifacts", ("a" * 64, "b" * 64))
    assert first != collection_root("artifacts", ("b" * 64, "a" * 64))
    assert first != collection_root("evidence", ("a" * 64, "b" * 64))
