from data_platform.layer4_access.m07_context_evidence_composer.domain import (
    ConflictGroup,
    render_statement,
)


def test_conflict_retains_all_sides_without_score_winner() -> None:
    conflict = ConflictGroup(
        "binding",
        "order-1",
        "status",
        "VALUE_MISMATCH",
        True,
        ("assertion-a", "assertion-b"),
        ("evidence-a", "evidence-b"),
    )
    assert conflict.material is True
    assert len(conflict.assertion_ids) == 2


def test_conditional_template_cannot_amplify_wording() -> None:
    statement, strength = render_statement("review", "after checks", conditional=True)
    assert statement.startswith("Conditionally:")
    assert strength == "CONDITIONAL"
