from datetime import UTC, datetime
from itertools import permutations

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.canonicalization import (
    canonical_structure,
    fingerprint,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    DuplicateIdentity,
)


@pytest.mark.unit
def test_fingerprint_is_stable_across_order_unicode_and_volatile_fields() -> None:
    items = [
        {"kind": "COLUMN", "identity": "e\u0301", "attributes": {"nullable": True}},
        {"kind": "RELATION", "identity": "public.t", "generated_at": "volatile"},
        {"kind": "INDEX", "identity": "public.t.idx", "attributes": {"unique": False}},
        {"kind": "CONSTRAINT", "identity": "public.t.pk", "attributes": {}},
        {"kind": "COLUMN", "identity": "public.t.id", "attributes": {"ordinal": 1}},
    ]
    expected = fingerprint(canonical_structure(items))
    for order in list(permutations(items))[:100]:
        assert fingerprint(canonical_structure(list(order))) == expected
    assert fingerprint({"at": datetime(2026, 1, 1, tzinfo=UTC), "value": 1.0})
    with pytest.raises(DuplicateIdentity):
        canonical_structure([items[0], items[0]])
