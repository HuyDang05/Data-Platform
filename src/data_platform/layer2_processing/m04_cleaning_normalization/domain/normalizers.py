"""Framework-free deterministic normalization primitives owned by the M04 domain."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from typing import Literal
from zoneinfo import ZoneInfo

import idna

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    CaseMode,
    NormalizedValueV1,
    UnicodeMode,
    WhitespaceMode,
)


@dataclass(frozen=True, slots=True)
class Transformation:
    reason_code: str
    before_checksum: str
    after_checksum: str


@dataclass(frozen=True, slots=True)
class NormalizationOutcome:
    value: NormalizedValueV1 | None
    transformations: tuple[Transformation, ...] = ()
    observation_code: str | None = None


def normalize_email(value: str) -> str:
    if value.count("@") != 1:
        raise ValueError("INVALID_EMAIL_SYNTAX")
    local, domain = value.rsplit("@", 1)
    if not local or not domain:
        raise ValueError("INVALID_EMAIL_SYNTAX")
    return f"{local}@{idna.encode(domain, uts46=False).decode('ascii').lower()}"


def normalize_phone(value: str, *, region: str | None = None, require_valid: bool = True) -> str:
    try:
        import phonenumbers
    except ImportError as exc:  # pragma: no cover - installation gate
        raise RuntimeError("PHONE_METADATA_UNAVAILABLE") from exc
    if not value.startswith("+") and not region:
        raise ValueError("PHONE_REGION_MISSING")
    try:
        parsed = phonenumbers.parse(value, region)
    except phonenumbers.NumberParseException as exc:
        # Provider data is untrusted. A syntactically invalid phone value is
        # field-level normalization evidence, not a module-level crash.
        raise ValueError("INVALID_PHONE") from exc
    if not phonenumbers.is_possible_number(parsed) or (
        require_valid and not phonenumbers.is_valid_number(parsed)
    ):
        raise ValueError("INVALID_PHONE")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def normalize_customer_code(value: str, *, strip_edges: bool = False) -> str:
    normalized = value.strip() if strip_edges else value
    if not normalized:
        raise ValueError("INVALID_CUSTOMER_CODE")
    return normalized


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
    cleaned = value.replace(grouping_separator, "") if grouping_separator else value
    if decimal_separator != ".":
        cleaned = cleaned.replace(decimal_separator, ".")
    try:
        result = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("INVALID_DECIMAL") from exc
    if not result.is_finite():
        raise ValueError("INVALID_DECIMAL")
    return (
        result.quantize(Decimal(1).scaleb(-scale), rounding=rounding)
        if scale is not None
        else result
    )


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


def parse_datetime(
    value: str,
    *,
    format_string: str,
    timezone_name: str | None = None,
    fold: int | None = None,
) -> tuple[str, str]:
    parsed = datetime.strptime(value, format_string)
    if parsed.tzinfo is None:
        if timezone_name is None:
            raise ValueError("TIMEZONE_MISSING")
        if fold not in {0, 1}:
            raise ValueError("DST_RESOLUTION_REQUIRED")
        parsed = parsed.replace(tzinfo=ZoneInfo(timezone_name), fold=fold)
    instant = parsed.astimezone(UTC)
    return instant.isoformat().replace("+00:00", "Z"), parsed.isoformat()


def normalize_text(
    value: str,
    *,
    unicode_mode: UnicodeMode,
    whitespace_mode: WhitespaceMode,
    case_mode: CaseMode,
) -> tuple[str, tuple[str, ...]]:
    current = value
    reasons: list[str] = []
    if unicode_mode != UnicodeMode.PRESERVE:
        form: Literal["NFC", "NFKC"] = "NFC" if unicode_mode == UnicodeMode.NFC else "NFKC"
        changed = unicodedata.normalize(form, current)
        if changed != current:
            reasons.append(f"UNICODE_{unicode_mode.value}")
        current = changed
    if whitespace_mode in {WhitespaceMode.TRIM_EDGES, WhitespaceMode.TRIM_AND_COLLAPSE}:
        changed = current.strip()
        if changed != current:
            reasons.append("WHITESPACE_TRIMMED")
        current = changed
    if whitespace_mode in {WhitespaceMode.COLLAPSE_INTERNAL, WhitespaceMode.TRIM_AND_COLLAPSE}:
        changed = re.sub(r"\s+", " ", current)
        if changed != current:
            reasons.append("WHITESPACE_COLLAPSED")
        current = changed
    functions = {
        CaseMode.LOWER: str.lower,
        CaseMode.UPPER: str.upper,
        CaseMode.CASEFOLD: str.casefold,
    }
    if case_mode in functions:
        changed = functions[case_mode](current)
        if changed != current:
            reasons.append(f"CASE_{case_mode.value}")
        current = changed
    return current, tuple(reasons)


__all__ = [
    "NormalizationOutcome",
    "Transformation",
    "convert_unit",
    "normalize_customer_code",
    "normalize_email",
    "normalize_money",
    "normalize_phone",
    "normalize_text",
    "parse_datetime",
    "parse_decimal",
]
