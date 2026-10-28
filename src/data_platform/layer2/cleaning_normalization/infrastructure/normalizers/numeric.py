"""Exact decimal, money and affine unit normalization."""

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation


def parse_decimal(
    value: str,
    *,
    decimal_separator: str = ".",
    grouping_separator: str | None = None,
    scale: int | None = None,
    rounding: str = ROUND_HALF_EVEN,
) -> Decimal:
    if decimal_separator == grouping_separator:
        raise ValueError("AMBIGUOUS_NUMERIC_SEPARATOR")
    cleaned = value
    if grouping_separator:
        cleaned = cleaned.replace(grouping_separator, "")
    if decimal_separator != ".":
        cleaned = cleaned.replace(decimal_separator, ".")
    try:
        result = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("INVALID_DECIMAL") from exc
    if not result.is_finite():
        raise ValueError("INVALID_DECIMAL")
    if scale is not None:
        result = result.quantize(Decimal(1).scaleb(-scale), rounding=rounding)
    return result


def normalize_money(value: Decimal, currency: str | None) -> tuple[str, str]:
    if currency is None or len(currency) != 3 or not currency.isalpha():
        raise ValueError("CURRENCY_AMBIGUOUS")
    return format(value, "f"), currency.upper()


def convert_unit(
    value: Decimal,
    *,
    source_unit: str,
    target_unit: str,
    multiplier: Decimal,
    offset: Decimal = Decimal(0),
    source_dimension: str,
    target_dimension: str,
) -> Decimal:
    if not source_unit or not target_unit or source_dimension != target_dimension:
        raise ValueError("UNIT_INCOMPATIBLE")
    return value * multiplier + offset


__all__ = ["convert_unit", "normalize_money", "parse_decimal"]
