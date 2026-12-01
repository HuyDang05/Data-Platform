from decimal import Decimal

import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    canonical_bytes,
    checksum,
)


def test_object_key_order_is_not_semantic_but_array_order_is() -> None:
    assert canonical_bytes({"b": 2, "a": Decimal("1.00")}) == canonical_bytes(
        {"a": Decimal("1.00"), "b": 2}
    )
    assert checksum("TEST", [1, 2]) != checksum("TEST", [2, 1])


def test_binary_float_and_non_finite_decimal_are_forbidden() -> None:
    with pytest.raises(TypeError):
        canonical_bytes(1.2)
    with pytest.raises(ValueError):
        canonical_bytes(Decimal("NaN"))
