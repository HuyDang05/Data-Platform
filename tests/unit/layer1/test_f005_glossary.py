"""Closed-taxonomy matching: exact, synonym, constraint, unmapped."""

from __future__ import annotations

from data_platform.layer1.application.ports.glossary_snapshot import GlossarySnapshotRecord
from data_platform.layer1.domain.glossary import (
    ConstraintStatus,
    MatchMethod,
    match_query,
)
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot


def _snapshot() -> GlossarySnapshotRecord:
    return FileGlossarySnapshot().load()


def test_exact_match_wins_over_fuzzy() -> None:
    snapshot = _snapshot()
    exact = match_query("Payroll", snapshot)
    fuzzy = match_query("Payrol", snapshot)
    assert exact.term_id == "term.concept.payroll"
    assert exact.match_method == MatchMethod.EXACT.value
    assert fuzzy.match_method == MatchMethod.FUZZY.value


def test_synonym_maps_existing_term_id() -> None:
    candidate = match_query("Nhân sự", _snapshot())
    assert candidate.term_id == "term.domain.hr"
    assert candidate.match_method == MatchMethod.SYNONYM.value
    assert candidate.constraint_status == ConstraintStatus.ACCEPTED.value


def test_abbreviation_maps_employee_identifier() -> None:
    candidate = match_query("ma_nv", _snapshot())
    assert candidate.term_id == "term.pii.employee_identifier"
    assert candidate.match_method == MatchMethod.ABBREVIATION.value


def test_incompatible_asset_type_is_rejected() -> None:
    candidate = match_query("Finance", _snapshot(), asset_type="MCP_TOOL")
    assert candidate.term_id == "term.domain.finance"
    assert candidate.constraint_status == ConstraintStatus.REJECTED.value


def test_wrong_domain_constraint_is_rejected() -> None:
    candidate = match_query(
        "Payroll",
        _snapshot(),
        required_domain="term.domain.finance",
    )
    assert candidate.constraint_status == ConstraintStatus.REJECTED.value


def test_unknown_term_is_unmapped_and_creates_no_term() -> None:
    candidate = match_query("InventedWidgetConcept", _snapshot())
    assert candidate.term_id is None
    assert candidate.unmapped_text == "InventedWidgetConcept"
    assert candidate.explanation == "UNMAPPED_TERM"
    assert candidate.constraint_status == ConstraintStatus.REJECTED.value
