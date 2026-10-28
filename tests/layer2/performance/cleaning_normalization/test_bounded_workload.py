from time import perf_counter

from data_platform.layer2.cleaning_normalization.infrastructure.normalizers import normalize_text
from data_platform.layer2.cleaning_normalization.public.v1 import (
    CaseMode,
    UnicodeMode,
    WhitespaceMode,
)


def test_bounded_text_corpus_completes_with_deterministic_results() -> None:
    corpus = tuple(f"  Customer {index:04d}  " for index in range(1000))
    started = perf_counter()
    first = tuple(
        normalize_text(
            item,
            unicode_mode=UnicodeMode.NFC,
            whitespace_mode=WhitespaceMode.TRIM_AND_COLLAPSE,
            case_mode=CaseMode.CASEFOLD,
        )[0]
        for item in corpus
    )
    second = tuple(
        normalize_text(
            item,
            unicode_mode=UnicodeMode.NFC,
            whitespace_mode=WhitespaceMode.TRIM_AND_COLLAPSE,
            case_mode=CaseMode.CASEFOLD,
        )[0]
        for item in corpus
    )
    assert first == second
    assert perf_counter() - started < 30
