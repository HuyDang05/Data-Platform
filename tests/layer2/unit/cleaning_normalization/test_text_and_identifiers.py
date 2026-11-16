import pytest

from data_platform.layer2.cleaning_normalization.infrastructure.normalizers import (
    normalize_customer_code,
    normalize_email,
    normalize_phone,
    normalize_text,
)
from data_platform.layer2.cleaning_normalization.public.v1 import (
    CaseMode,
    UnicodeMode,
    WhitespaceMode,
)


def test_text_pipeline_is_unicode_then_whitespace_then_case() -> None:
    value, reasons = normalize_text(
        "  A\u0301  B ",
        unicode_mode=UnicodeMode.NFC,
        whitespace_mode=WhitespaceMode.TRIM_AND_COLLAPSE,
        case_mode=CaseMode.LOWER,
    )
    assert value == "á b"
    assert reasons == ("UNICODE_NFC", "WHITESPACE_TRIMMED", "WHITESPACE_COLLAPSED", "CASE_LOWER")


def test_identifiers_preserve_local_part_and_leading_zero() -> None:
    assert normalize_email("User@EXAMPLE.com") == "User@example.com"
    assert normalize_customer_code("00120") == "00120"
    with pytest.raises(ValueError, match="PHONE_REGION_MISSING"):
        normalize_phone("0901234567")
    with pytest.raises(ValueError, match="INVALID_PHONE"):
        normalize_phone("+not-a-number")
    assert normalize_phone("+84901234567") == "+84901234567"
