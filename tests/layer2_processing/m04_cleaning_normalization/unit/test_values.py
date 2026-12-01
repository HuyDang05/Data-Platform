from data_platform.layer2_processing.m04_cleaning_normalization.domain import classify
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    EmptySubtype,
    FieldState,
)


def test_source_states_remain_distinct() -> None:
    assert classify(present=False, raw=None).state == FieldState.MISSING
    assert classify(present=True, raw=None).state == FieldState.EXPLICIT_NULL
    assert classify(present=True, raw="").empty_subtype == EmptySubtype.ZERO_LENGTH
    assert classify(present=True, raw="  ").empty_subtype == EmptySubtype.WHITESPACE_ONLY
    assert (
        classify(present=True, raw="N/A", unknown_tokens=frozenset({"N/A"})).state
        == FieldState.UNKNOWN
    )
    assert (
        classify(present=True, raw="***", redacted_tokens=frozenset({"***"})).state
        == FieldState.REDACTED
    )
    assert classify(present=True, raw="value").state == FieldState.VALID
