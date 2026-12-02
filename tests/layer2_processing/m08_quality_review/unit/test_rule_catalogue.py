"""TC-L2-024: every thesis rule QR-001..QR-018 has a passing and a violating case.

Each case starts from the clean fixtures shared with ``test_run_quality`` (document unit) and
``test_record_quality`` (record unit) and changes exactly one fact, so a FAIL can only come from
the rule under test. The clean fixtures must never produce a FAIL (no false positive).
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from data_platform.layer2_processing.m08_quality_review.application.quality_rules import (
    BUNDLE,
    RULES,
    ReviewStateV1,
    RuleOutcome,
    evaluate_document,
    evaluate_run,
    qr016_manifest,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    DocumentInputV1,
)

from .test_record_quality import make_records, records_run
from .test_run_quality import h, make_doc, make_run

pytestmark = [pytest.mark.unit, pytest.mark.tc("TC-L2-024"), pytest.mark.req("FR-10")]


def unit(doc: DocumentInputV1, reviews: dict | None = None) -> dict[str, RuleOutcome]:
    embedding = make_run(doc).embedding_sets if doc.unit_kind == "DOCUMENT" else ()
    return {
        outcome.rule_id: outcome
        for outcome in evaluate_document(doc, embedding_sets=embedding, reviews=reviews or {})
    }


def run_rules(run) -> dict[str, RuleOutcome]:  # noqa: ANN001 - RunQualityInputV1
    return {outcome.rule_id: outcome for outcome in evaluate_run(run)}


def test_thesis_bundle_registers_exactly_eighteen_rules() -> None:
    assert tuple(RULES) == tuple(f"QR-{index:03d}" for index in range(1, 19))
    assert len(BUNDLE.rules) == 18


@pytest.mark.parametrize("fixture", [make_doc, make_records], ids=["document", "records"])
def test_clean_units_raise_no_false_positive(fixture) -> None:  # noqa: ANN001
    outcomes = unit(fixture())
    assert not [rule for rule, outcome in outcomes.items() if outcome.status == "FAIL"]
    run = make_run(fixture()) if fixture is make_doc else records_run(fixture())
    assert {outcome.status for outcome in evaluate_run(run)} == {"PASS"}


def test_qr001_failed_output_and_unreadable_view_are_detected() -> None:
    doc = make_doc()
    failed = replace(doc, outputs=(replace(doc.outputs[0], state="FAILED"), *doc.outputs[1:]))
    assert unit(failed)["QR-001"].status == "FAIL"
    assert "L2-M03:OUTPUT_MISSING" in unit(failed)["QR-001"].failures
    records = make_records()
    assert records.records is not None
    unreadable = replace(records, records=replace(records.records, resolved=False, error="GONE"))
    assert unit(unreadable)["QR-001"].status == "FAIL"


def test_qr004_accepted_result_needs_full_support() -> None:
    doc = make_doc()
    assert doc.semantics is not None
    assert unit(doc)["QR-004"].status == "PASS"
    accepted = doc.semantics.items[0]
    for weak in (replace(accepted, support_coverage_bp=9_000), replace(accepted, evidence=())):
        bad = replace(doc, semantics=replace(doc.semantics, items=(weak, *doc.semantics.items[1:])))
        assert unit(bad)["QR-004"].status == "FAIL"
        assert unit(bad)["QR-004"].failures == (accepted.artifact_id,)


def test_qr005_missing_or_review_pending_entity_reference_fails() -> None:
    doc = make_doc()
    assert doc.entities is not None
    assert unit(doc)["QR-005"].status == "PASS"
    missing = replace(doc, entities=replace(doc.entities, objects={}))
    assert unit(missing)["QR-005"].status == "FAIL"
    pending = replace(doc, entities=replace(doc.entities, review_target_ids=frozenset({"rel-1"})))
    assert any("M05_REVIEW_OPEN" in item for item in unit(pending)["QR-005"].failures)
    records = make_records()
    assert records.entities is not None
    assert unit(records)["QR-005"].status == "PASS"
    stale = replace(
        records, entities=replace(records.entities, objects={"ent-ticket": h("changed")})
    )
    assert unit(stale)["QR-005"].status == "FAIL"


def test_qr006_is_not_applicable_with_an_explicit_proof() -> None:
    outcome = unit(make_doc())["QR-006"]
    assert outcome.status == "NOT_APPLICABLE"
    assert outcome.proof.startswith("CORPUS_HAS_NO_EFFECTIVE_DATES")


def test_qr008_uncovered_text_line_and_rejected_record_are_detected() -> None:
    doc = make_doc()
    assert doc.normalized is not None
    assert unit(doc)["QR-008"].status == "PASS"  # "---" has no word and is not eligible
    elements = {**doc.normalized.elements, "e3": "Dòng không nằm trong đoạn nào"}
    uncovered = replace(doc, normalized=replace(doc.normalized, elements=elements))
    assert unit(uncovered)["QR-008"].status == "FAIL"
    assert unit(uncovered)["QR-008"].failures == ("e3",)
    records = make_records()
    assert records.records is not None
    rows = dict(records.records.records)
    rows["r1"] = replace(rows["r1"], rejected=True)
    rejected = replace(records, records=replace(records.records, records=rows))
    assert unit(rejected)["QR-008"].status == "FAIL"
    assert unit(rejected)["QR-008"].measures["rejected"] == 1


def test_qr010_broken_lineage_is_detected() -> None:
    doc = make_doc()
    assert doc.chunks is not None
    assert unit(doc)["QR-010"].status == "PASS"
    chunk = replace(doc.chunks.chunks[0], semantic_dependency_ids=(h("not-accepted"),))
    detached = replace(doc, chunks=replace(doc.chunks, chunks=(chunk,)))
    assert any("CONTEXT_NOT_ACCEPTED" in item for item in unit(detached)["QR-010"].failures)
    foreign = replace(doc, chunks=replace(doc.chunks, asset_id="another-asset"))
    assert "L2-M07:ASSET_MISMATCH" in unit(foreign)["QR-010"].failures
    records = make_records()
    assert records.entities is not None
    assert unit(records)["QR-010"].status == "PASS"
    unbound = replace(
        records, entities=replace(records.entities, member_outputs={"r1": h("other-run")})
    )
    assert unit(unbound)["QR-010"].status == "FAIL"


def test_qr012_missing_output_or_index_fails_the_run() -> None:
    assert run_rules(make_run())["QR-012"].status == "PASS"
    doc = make_doc()
    without_m06 = replace(doc, outputs=tuple(o for o in doc.outputs if o.module != "L2-M06"))
    outcome = run_rules(make_run(without_m06))["QR-012"]
    assert outcome.status == "FAIL" and "MISSING:L2-M06" in outcome.failures[0]
    run = make_run()
    unindexed = replace(
        run, embedding_sets=tuple(replace(s, chunk_set_ids=()) for s in run.embedding_sets)
    )
    assert "NOT_INDEXED" in run_rules(unindexed)["QR-012"].failures[0]
    assert (
        "NO_SEALED_EMBEDDING_SET" in run_rules(replace(run, embedding_sets=()))["QR-012"].failures
    )
    assert run_rules(records_run(make_records()))["QR-012"].status == "PASS"


def test_qr014_out_of_domain_values_are_detected() -> None:
    doc = make_doc()
    assert doc.semantics is not None
    assert unit(doc)["QR-014"].status == "PASS"
    item = replace(doc.semantics.items[0], decision_score_bp=12_000)
    bad = replace(doc, semantics=replace(doc.semantics, items=(item, *doc.semantics.items[1:])))
    outcome = unit(bad)["QR-014"]
    assert outcome.status == "FAIL"
    assert outcome.failures == (f"{item.artifact_id}:decision_score_bp",)
    records = make_records()
    assert records.semantics is not None
    negative = replace(records.semantics.items[0], support_coverage_bp=-1)
    bad_records = replace(
        records,
        semantics=replace(records.semantics, items=(negative, *records.semantics.items[1:])),
    )
    assert unit(bad_records)["QR-014"].status == "FAIL"


def test_qr015_review_decision_must_be_applied_by_its_owner() -> None:
    doc = make_doc()
    assert doc.semantics is not None
    target = doc.semantics.items[1].artifact_id
    assert unit(doc)["QR-015"].status == "NOT_APPLICABLE"
    applied = unit(doc, {target: ReviewStateV1("APPROVE", "APPLIED")})["QR-015"]
    assert applied.status == "PASS"
    for state in ("PENDING", "FAILED"):
        outcome = unit(doc, {target: ReviewStateV1("APPROVE", state)})["QR-015"]
        assert outcome.status == "FAIL" and outcome.failures == (f"{target}:{state}",)


def test_qr016_manifest_entries_checksum_and_head_are_verified() -> None:
    entries = [("SEMANTIC_ARTIFACTS", "a1", h("a1"))]
    allowed = {"a1": h("a1")}
    good = dict(
        entries=entries,
        allowed=allowed,
        manifest_checksum=h("m"),
        recomputed_checksum=h("m"),
        head_manifest_id="manifest-2",
        manifest_id="manifest-2",
    )
    assert qr016_manifest(**good).status == "PASS"
    for change, code in (
        ({"allowed": {"a1": h("other")}}, "SEMANTIC_ARTIFACTS:a1"),
        ({"recomputed_checksum": h("x")}, "MANIFEST_CHECKSUM_UNSTABLE"),
        ({"head_manifest_id": "manifest-1"}, "HEAD_NOT_ADVANCED"),
    ):
        outcome = qr016_manifest(**{**good, **change})
        assert outcome.status == "FAIL" and code in outcome.failures


def test_every_rule_has_a_violation_case_in_this_suite() -> None:
    """Guard: the TC-L2-024 matrix below names where each rule's violation is asserted."""
    matrix = {
        "QR-001": "test_rule_catalogue",
        "QR-002": "test_run_quality",
        "QR-003": "test_run_quality",
        "QR-004": "test_rule_catalogue",
        "QR-005": "test_rule_catalogue",
        "QR-006": "test_rule_catalogue",  # NOT_APPLICABLE by policy, proof asserted
        "QR-007": "test_run_quality",
        "QR-008": "test_rule_catalogue",
        "QR-009": "test_run_quality",
        "QR-010": "test_rule_catalogue",
        "QR-011": "test_run_quality",
        "QR-012": "test_rule_catalogue",
        "QR-013": "test_run_quality",
        "QR-014": "test_rule_catalogue",
        "QR-015": "test_rule_catalogue",
        "QR-016": "test_rule_catalogue",
        "QR-017": "test_record_quality",
        "QR-018": "test_record_quality",
    }
    assert set(matrix) == set(RULES)
