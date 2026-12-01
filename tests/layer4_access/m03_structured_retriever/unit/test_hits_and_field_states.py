from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.domain.hits import (
    DocumentElement,
    EntityMember,
    EntityRelation,
    FieldState,
    FieldValue,
    NormalizedValue,
    SemanticFact,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    "state", ["VALID", "MISSING", "EXPLICIT_NULL", "EMPTY", "UNKNOWN", "INVALID", "REDACTED"]
)
def test_all_seven_field_states_remain_distinct(state: str) -> None:
    value = NormalizedValue("TEXT", value="x") if state == "VALID" else None
    empty = "ZERO_LENGTH" if state == "EMPTY" else None
    field = FieldValue(FieldState(state), value=value, empty_subtype=empty)
    assert field.state.value == state


@pytest.mark.unit
def test_money_quantity_and_recursive_values_preserve_metadata() -> None:
    money = NormalizedValue("MONEY", value="12.30", currency="VND")
    quantity = NormalizedValue("QUANTITY", value="1.250", unit="kg")
    nested = NormalizedValue("ARRAY", items=(money, quantity))
    assert nested.items == (money, quantity)
    assert money.currency == "VND" and quantity.unit == "kg"
    with pytest.raises(ValueError):
        NormalizedValue("MONEY", value="12.30")


@pytest.mark.unit
def test_non_value_states_cannot_carry_values() -> None:
    with pytest.raises(ValueError):
        FieldValue(FieldState.REDACTED, value=NormalizedValue("TEXT", value="secret"))


@pytest.mark.unit
def test_member_relation_fact_and_document_invariants() -> None:
    assert EntityMember("e", "m", "mv", "ACTIVE", decision_id="d").decision_id == "d"
    relation = EntityRelation("r", "s", "owns", "o", "OUTBOUND")
    assert (relation.subject_id, relation.object_id) == ("s", "o")
    assert SemanticFact("f", "risk", ("s",), "HUMAN_REVIEWED").disposition == "ACCEPTED"
    document = DocumentElement("doc", "el", 1, "PARAGRAPH", "a" * 64, {"page": 1})
    assert document.citation_locator["page"] == 1
    with pytest.raises(ValueError):
        SemanticFact("f", "risk", ("s",), "MACHINE", disposition="REJECTED")
