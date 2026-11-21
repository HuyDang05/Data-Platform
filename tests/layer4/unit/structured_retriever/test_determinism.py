from __future__ import annotations

import pytest

from data_platform.layer4.structured_retriever.domain.canonicalization import canonical_digest


@pytest.mark.unit
def test_set_like_values_are_deterministic_without_reordering_pages() -> None:
    left = canonical_digest({"scopes": {"b", "a"}, "page": ["hit-2", "hit-1"]})
    right = canonical_digest({"page": ["hit-2", "hit-1"], "scopes": {"a", "b"}})
    reordered = canonical_digest({"scopes": {"a", "b"}, "page": ["hit-1", "hit-2"]})
    assert left == right
    assert left != reordered
