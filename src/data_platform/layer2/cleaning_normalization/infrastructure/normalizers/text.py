"""Deterministic Unicode, whitespace and case adapter."""

import re
import unicodedata
from typing import Literal

from data_platform.layer2.cleaning_normalization.public.v1 import (
    CaseMode,
    UnicodeMode,
    WhitespaceMode,
)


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
    case_functions = {
        CaseMode.LOWER: str.lower,
        CaseMode.UPPER: str.upper,
        CaseMode.CASEFOLD: str.casefold,
    }
    if case_mode in case_functions:
        changed = case_functions[case_mode](current)
        if changed != current:
            reasons.append(f"CASE_{case_mode.value}")
        current = changed
    return current, tuple(reasons)


__all__ = ["normalize_text"]
