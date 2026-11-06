from data_platform.layer2.semantic_enrichment.domain.conditions import (
    Condition,
    ConditionOperator,
    TruthValue,
)
from data_platform.layer2.semantic_enrichment.domain.relations import (
    RelationType,
    SemanticRelation,
    project_or_create,
)
from data_platform.layer2.semantic_enrichment.domain.subjects import ExactSubject, SubjectKind

SHA = "a" * 64


def test_t06_04_three_valued_conditions_preserve_unknown() -> None:
    condition = Condition(
        ConditionOperator.AND,
        TruthValue.UNKNOWN,
        children=(
            Condition(ConditionOperator.ATOM, TruthValue.TRUE, expression_code="delivered"),
            Condition(ConditionOperator.ATOM, TruthValue.UNKNOWN, expression_code="inspected"),
        ),
    )
    assert condition.evaluate() == TruthValue.UNKNOWN


def test_t06_11_m05_relation_is_projected_not_duplicated() -> None:
    source = ExactSubject("org-1", SubjectKind.CANONICAL_ENTITY, "customer-1", 1, SHA)
    target = ExactSubject("org-1", SubjectKind.RECORD, "order-1", 1, SHA)
    proposed = SemanticRelation("semantic-1", RelationType.PLACED, source, target, None, SHA)
    projected = project_or_create(
        proposed, {("customer-1", "order-1", RelationType.PLACED): "m05-relation-1"}
    )
    assert projected.upstream_relation_id == "m05-relation-1"
