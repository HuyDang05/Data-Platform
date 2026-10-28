from decimal import Decimal

import pytest

from data_platform.layer2.cleaning_normalization.infrastructure.normalizers import (
    convert_unit,
    normalize_money,
    parse_datetime,
    parse_decimal,
)


def test_temporal_requires_timezone_evidence() -> None:
    with pytest.raises(ValueError, match="TIMEZONE_MISSING"):
        parse_datetime("2026-10-28 10:00", format_string="%Y-%m-%d %H:%M")
    instant, original = parse_datetime(
        "2026-10-28 10:00",
        format_string="%Y-%m-%d %H:%M",
        timezone_name="Asia/Ho_Chi_Minh",
        fold=0,
    )
    assert instant == "2026-10-28T03:00:00Z"
    assert "+07:00" in original


def test_decimal_money_and_affine_unit_are_exact() -> None:
    value = parse_decimal("1.234,50", decimal_separator=",", grouping_separator=".", scale=2)
    assert value == Decimal("1234.50")
    assert normalize_money(value, "vnd") == ("1234.50", "VND")
    assert convert_unit(
        Decimal("0"),
        source_unit="C",
        target_unit="F",
        multiplier=Decimal("1.8"),
        offset=Decimal("32"),
        source_dimension="temperature",
        target_dimension="temperature",
    ) == Decimal("32.0")
