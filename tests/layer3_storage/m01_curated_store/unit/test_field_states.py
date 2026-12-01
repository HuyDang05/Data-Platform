import pytest

from data_platform.layer3_storage.m01_curated_store.domain.fields import (
    Classification,
    CuratedField,
    EmptySubtype,
    FieldState,
    NormalizedValue,
    ValueKind,
)

SHA = "a" * 64
CLASSIFICATION = Classification("INTERNAL", "class-1")


def _field(state: FieldState) -> CuratedField:
    return CuratedField(
        state=state,
        value=NormalizedValue(ValueKind.TEXT, value="Ada") if state is FieldState.VALID else None,
        empty_subtype=EmptySubtype.ZERO_LENGTH if state is FieldState.EMPTY else None,
        classification=CLASSIFICATION,
        evidence_reference_ids=("evidence-1",),
        field_checksum=SHA,
    )


@pytest.mark.unit
def test_all_seven_states_round_trip_without_null_coercion() -> None:
    fields = tuple(_field(state) for state in FieldState)
    assert {field.state.value for field in fields} == {
        "VALID",
        "MISSING",
        "EXPLICIT_NULL",
        "EMPTY",
        "UNKNOWN",
        "INVALID",
        "REDACTED",
    }
    assert fields[0].value == NormalizedValue(ValueKind.TEXT, value="Ada")
    assert all(field.value is None for field in fields if field.state is not FieldState.VALID)


@pytest.mark.unit
def test_nested_values_empty_subtypes_classification_and_evidence_are_exact() -> None:
    nested = NormalizedValue(
        ValueKind.OBJECT,
        entries=(
            (
                "tags",
                NormalizedValue(
                    ValueKind.ARRAY,
                    items=(NormalizedValue(ValueKind.TEXT, value="vip"),),
                ),
            ),
        ),
    )
    assert nested.entries is not None and nested.entries[0][1].items is not None
    assert _field(FieldState.EMPTY).empty_subtype is EmptySubtype.ZERO_LENGTH
    assert _field(FieldState.REDACTED).classification == CLASSIFICATION
    assert _field(FieldState.UNKNOWN).evidence_reference_ids == ("evidence-1",)


@pytest.mark.unit
def test_invalid_state_value_combinations_fail_closed() -> None:
    with pytest.raises(ValueError):
        CuratedField(
            FieldState.MISSING,
            NormalizedValue(ValueKind.TEXT, value="smuggled"),
            None,
            CLASSIFICATION,
            ("evidence-1",),
            SHA,
        )
    with pytest.raises(ValueError):
        CuratedField(FieldState.EMPTY, None, None, CLASSIFICATION, ("evidence-1",), SHA)
