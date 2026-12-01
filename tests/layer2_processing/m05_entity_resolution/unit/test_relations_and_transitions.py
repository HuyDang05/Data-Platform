import pytest

from data_platform.layer2_processing.m05_entity_resolution.domain import (
    build_transition,
    validate_relation,
    validate_supersession,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityType, RelationType


def test_typed_relations_conservation_and_acyclic_heads() -> None:
    validate_relation(RelationType.PLACED, EntityType.CUSTOMER, EntityType.ORDER)
    with pytest.raises(ValueError):
        validate_relation(RelationType.PLACED, EntityType.ORDER, EntityType.CUSTOMER)
    transition = build_transition("SPLIT", (("a", "b"),), (("a",), ("b",)), reviewed=True)
    assert transition.anchor == "a"
    with pytest.raises(ValueError):
        build_transition("MERGE", (("a",), ("b",)), (("a", "b"),), reviewed=False)
    validate_supersession({"s1": ("s2",)}, {"s2"})
    with pytest.raises(ValueError):
        validate_supersession({"s1": ("s2",), "s2": ("s1",)}, set())
