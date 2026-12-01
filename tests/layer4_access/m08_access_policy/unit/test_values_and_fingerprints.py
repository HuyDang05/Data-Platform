import pytest

from data_platform.layer4_access.m08_access_policy.domain.fingerprints import (
    fingerprint,
    normalize_checksum,
)
from data_platform.layer4_access.m08_access_policy.domain.values import normalize_values


def test_canonical_values_and_fingerprints() -> None:
    assert normalize_values(("b", "a", "a")) == ("a", "b")
    assert fingerprint({"b": 2, "a": 1}) == fingerprint({"a": 1, "b": 2})
    assert normalize_checksum("A" * 64) == "sha256:" + "a" * 64
    with pytest.raises(ValueError):
        normalize_checksum("bad")
