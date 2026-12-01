"""Thesis M08: deterministic rules, gate, manifest, review effects (in memory)."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

import pytest

from data_platform.layer2_processing.m08_quality_review.application.quality_rules import (
    BUNDLE,
    evaluate_document,
    evaluate_run,
)
from data_platform.layer2_processing.m08_quality_review.application.run_quality import (
    EvaluateRunQuality,
    ThesisReviewService,
)
from data_platform.layer2_processing.m08_quality_review.domain.manifests import ManifestLifecycle
from data_platform.layer2_processing.m08_quality_review.infrastructure.db import InMemoryUnitOfWork
from data_platform.layer2_processing.m08_quality_review.public.v1.review import (
    AppliedReviewReceiptV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    ChunkLineV1,
    ChunkSetViewV1,
    ChunkViewV1,
    DocumentInputV1,
    EmbeddingSetViewV1,
    EntityViewV1,
    EvidenceRefV1,
    NormalizedViewV1,
    OutputRefV1,
    QualityRunCommandV1,
    RunQualityInputV1,
    SemanticItemV1,
    SemanticViewV1,
)

ORG = "thesis-org"


def h(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def make_doc(
    asset: str = "asset-1", *, text: str = "Khách QH-CUST-000040 yêu cầu hoàn tiền"
) -> DocumentInputV1:
    ids = {
        module: str(UUID(hex=h(f"{asset}:{module}")[:32]))
        for module in ("M03", "M04", "M05", "M06", "M07")
    }
    kinds = {
        "M03": "DOCUMENT_EXTRACTION_BATCH",
        "M04": "NORMALIZATION_BATCH",
        "M05": "ENTITY_RESOLUTION_BATCH",
        "M06": "SEMANTIC_BATCH",
        "M07": "CHUNK_SET",
    }
    outputs = tuple(
        OutputRefV1(
            f"{asset}:{module}",
            f"L2-{module}",
            kinds[module],
            ids[module],
            1,
            h(f"{asset}:{module}:sum"),
        )
        for module in kinds
    )
    accepted = SemanticItemV1(
        artifact_id=h(f"{asset}:accepted"),
        logical_id=h(f"{asset}:accepted:logical"),
        version=1,
        artifact_kind="SEMANTIC_METADATA",
        checksum=h(f"{asset}:accepted:sum"),
        disposition="ACCEPTED",
        acceptance_basis="MACHINE",
        semantic_key="document.topic.refund",
        decision_score_bp=9500,
        support_coverage_bp=10_000,
        evidence=(
            EvidenceRefV1("L2-M04", "NORMALIZED_DOCUMENT_ELEMENT", "e1", h("e1"), "PRIMARY"),
            EvidenceRefV1("L2-M05", "ENTITY_RELATION", "rel-1", h("rel-1"), "CORROBORATING"),
        ),
    )
    review = SemanticItemV1(
        artifact_id=h(f"{asset}:review"),
        logical_id=h(f"{asset}:review:logical"),
        version=1,
        artifact_kind="SEMANTIC_METADATA",
        checksum=h(f"{asset}:review:sum"),
        disposition="REVIEW_REQUIRED",
        semantic_key="document.topic.cod",
        decision_score_bp=8750,
        support_coverage_bp=10_000,
        reason_codes=("MODEL_ONLY_REQUIRES_REVIEW",),
        evidence=(
            EvidenceRefV1("L2-M04", "NORMALIZED_DOCUMENT_ELEMENT", "e1", h("e1"), "PRIMARY"),
        ),
    )
    chunk = ChunkViewV1(
        chunk_id=h(f"{asset}:chunk"),
        ordinal=0,
        text=text,
        token_count=7,
        oversized=False,
        content_checksum=h(f"{asset}:chunk:content"),
        lines=(ChunkLineV1("e1", "PRIMARY", text, 0, len(text), 0, len(text)),),
        semantic_dependency_ids=(accepted.artifact_id,),
        citation_coverage_bp=10_000,
        source_coverage_bp=10_000,
        dense=(1.0, 0.0, 0.0, 0.0),
        lexical=((0, 1.2), (3, 0.4)),
    )
    m04 = next(item for item in outputs if item.module == "L2-M04")
    return DocumentInputV1(
        asset_id=asset,
        display_name=f"{asset}.pdf",
        mime_type="application/pdf",
        outputs=outputs,
        normalized=NormalizedViewV1(
            m04.artifact_id, m04.checksum, True, None, {"e1": text, "e2": "---"}
        ),
        entities=EntityViewV1(
            outputs[2].artifact_id,
            outputs[2].checksum,
            True,
            None,
            1,
            1,
            1,
            0,
            {"rel-1": h("rel-1")},
        ),
        semantics=SemanticViewV1(
            outputs[3].artifact_id,
            outputs[3].checksum,
            True,
            None,
            {"accepted": 1, "review_required": 1, "rejected": 0},
            (accepted, review),
            run_id=str(uuid4()),
            step_id=str(uuid4()),
            input_root=h("input"),
        ),
        chunks=ChunkSetViewV1(
            outputs[4].artifact_id,
            outputs[4].checksum,
            True,
            None,
            True,
            m04.artifact_id,
            asset,
            (chunk.chunk_id,),
            (chunk,),
        ),
    )


def make_run(*docs: DocumentInputV1) -> RunQualityInputV1:
    docs = docs or (make_doc(),)
    set_ids = tuple(doc.chunks.chunk_set_id for doc in docs if doc.chunks)
    return RunQualityInputV1(
        organization_id=ORG,
        run_id=str(uuid4()),
        root_run_id="root-run",
        snapshot_id=str(uuid4()),
        snapshot_checksum=h("snapshot"),
        policy_id="thesis-m01-m08-v1",
        expected_output_set_checksum=h("outputs"),
        derived_output_set_checksum=h("outputs"),
        documents=docs,
        step_effects=tuple(
            (f"{doc.asset_id}:{index}", h(f"{doc.asset_id}:{index}"))
            for doc in docs
            for index in range(5)
        ),
        embedding_sets=(
            EmbeddingSetViewV1(
                "DENSE",
                "dense-set",
                "REAL_MODEL",
                "DENSE_FLOAT32_L2",
                4,
                len(docs),
                "fp",
                h("dense"),
                set_ids,
            ),
            EmbeddingSetViewV1(
                "LEXICAL",
                "lex-set",
                "LEXICAL",
                "SPARSE_BM25",
                10,
                len(docs),
                "fp2",
                h("lex"),
                set_ids,
                10,
            ),
        ),
    )


def statuses(doc: DocumentInputV1, run: RunQualityInputV1 | None = None) -> dict[str, str]:
    run = run or make_run(doc)
    return {
        item.rule_id: item.status
        for item in evaluate_document(doc, embedding_sets=run.embedding_sets, reviews={})
    }


def test_clean_document_passes_every_hard_rule() -> None:
    result = statuses(make_doc())
    assert {key for key, value in result.items() if value == "FAIL"} == set()
    assert result["QR-006"] == "NOT_APPLICABLE"  # explicit proof, not skipped
    assert result["QR-013"] == "WARN"  # one M06 artifact still waits for review
    assert {item.status for item in evaluate_run(make_run())} == {"PASS"}


def test_broken_vector_and_citation_fail_the_document() -> None:
    doc = make_doc()
    chunks = doc.chunks
    assert chunks is not None
    bad_chunk = replace(
        chunks.chunks[0],
        dense=(1.5, 0.0, 0.0, 0.0),
        lines=(replace(chunks.chunks[0].lines[0], element_id="missing"),),
    )
    bad = replace(doc, chunks=replace(chunks, chunks=(bad_chunk,)))
    result = statuses(bad)
    assert result["QR-009"] == "FAIL"
    assert result["QR-003"] == "FAIL"


def test_unmasked_pii_fails_and_masked_text_passes() -> None:
    assert (
        statuses(make_doc(text="Liên hệ an.nguyen@example.com hoặc 0912 345 678"))["QR-007"]
        == "FAIL"
    )
    assert (
        statuses(make_doc(text="Liên hệ [ẨN] hoặc [ẨN], mã QH-ORD-2026-000097"))["QR-007"] == "PASS"
    )


def test_shared_artifact_is_not_a_duplicate_but_a_conflicting_one_is() -> None:
    first, second = make_doc("a"), make_doc("b")
    shared = first.semantics.items[0] if first.semantics else None
    assert shared is not None and second.semantics is not None
    same = replace(second, semantics=replace(second.semantics, items=(shared,)))
    assert {item.rule_id: item.status for item in evaluate_run(make_run(first, same))}[
        "QR-011"
    ] == "PASS"
    conflict = replace(
        second, semantics=replace(second.semantics, items=(replace(shared, checksum=h("x")),))
    )
    assert {item.rule_id: item.status for item in evaluate_run(make_run(first, conflict))}[
        "QR-011"
    ] == "FAIL"


def test_output_set_mismatch_fails_the_run() -> None:
    run = replace(make_run(), derived_output_set_checksum=h("other"))
    assert {item.rule_id: item.status for item in evaluate_run(run)}["QR-002"] == "FAIL"


class Reader:
    def __init__(self, run: RunQualityInputV1) -> None:
        self.run = run
        self.calls = 0

    def __call__(
        self, command: QualityRunCommandV1, *, heartbeat: Any = None, progress: Any = None
    ) -> RunQualityInputV1:
        self.calls += 1
        if progress is not None:
            progress("READ_M06", 1, 2)
        return self.run


class Owner:
    def __init__(self) -> None:
        self.receipts: dict[str, AppliedReviewReceiptV1] = {}

    def apply(self, outcome: Any, *, expected_root: str) -> AppliedReviewReceiptV1:
        receipt = AppliedReviewReceiptV1(
            organization_id=outcome.organization_id,
            receipt_id=h(outcome.outcome_id),
            outcome_id=outcome.outcome_id,
            target=outcome.target,
            binding=outcome.binding,
            application_state="APPLIED",
            result_object_id=h(f"{outcome.target.object_id}:v2"),
            result_checksum=h(f"{outcome.target.object_id}:v2:sum"),
            applied_at=datetime.now(UTC),
            receipt_checksum=outcome.outcome_checksum,
        )
        self.receipts[outcome.outcome_id] = receipt
        return receipt

    def query(self, organization_id: str, outcome_id: str) -> AppliedReviewReceiptV1 | None:
        return self.receipts.get(outcome_id)


def command(effect: str = "effect-1") -> QualityRunCommandV1:
    return QualityRunCommandV1(ORG, uuid4(), uuid4(), uuid4(), h(effect), uuid4(), h("outputs"))


def test_evaluation_publishes_partial_manifest_and_is_idempotent() -> None:
    memory = InMemoryUnitOfWork()
    reader = Reader(make_run())
    evaluate = EvaluateRunQuality(lambda: memory, reader)
    first = evaluate(command())
    again = evaluate(command())
    assert first.gate == "REVIEW_REQUIRED" and first.completeness == "PARTIAL"
    assert again.created is False and again.manifest_id == first.manifest_id
    assert reader.calls == 1
    manifest = memory.publication.get_manifest(ORG, first.manifest_id)
    assert manifest is not None and manifest.lifecycle == ManifestLifecycle.PUBLISHED
    assert [item.reason_code for item in manifest.omissions] == ["REVIEW_PENDING"]
    report = memory.records.get("quality_reports", ORG, first.report_id)
    assert report is not None and report.body["bundle"]["checksum"] == BUNDLE.checksum
    assert report.body["receipt_rules"][0]["status"] == "PASS"
    # Same inputs on a new step (e.g. a replay) reuse the same manifest version.
    same = evaluate(command("effect-2"))
    assert same.manifest_id == first.manifest_id and same.report_id == first.report_id


def test_review_decision_moves_item_from_omissions_into_a_new_manifest_version() -> None:
    memory = InMemoryUnitOfWork()
    run = make_run()
    evaluate = EvaluateRunQuality(lambda: memory, Reader(run))
    first = evaluate(command())
    owner = Owner()
    reviews = ThesisReviewService(lambda: memory, owner)
    requirement = run.documents[0].semantics.items[1].artifact_id  # type: ignore[union-attr]
    with pytest.raises(ValueError, match="L2-M08-ACTION-NOT-SUPPORTED"):
        reviews.decide(ORG, requirement, action="EDIT", reason="sửa", actor_id="reviewer")
    decided = reviews.decide(
        ORG, requirement, action="APPROVE", reason="Đúng với tài liệu", actor_id="reviewer"
    )
    assert decided["effect_state"] == "APPLIED"
    # A repeated identical decision is idempotent; a conflicting one is refused.
    assert (
        reviews.decide(ORG, requirement, action="APPROVE", reason="lại", actor_id="reviewer")[
            "effect_state"
        ]
        == "APPLIED"
    )
    with pytest.raises(Exception, match="ALREADY-DECIDED"):
        reviews.decide(ORG, requirement, action="REJECT", reason="đổi ý", actor_id="reviewer")
    effect = memory.quality_review.get_effect(ORG, decided["decision_id"])
    assert effect is not None and effect.state.value == "APPLIED"
    second = evaluate(command("effect-after-review"))
    assert second.gate == "PASS" and second.completeness == "COMPLETE"
    assert second.manifest_id != first.manifest_id
    new = memory.publication.get_manifest(ORG, second.manifest_id)
    old = memory.publication.get_manifest(ORG, first.manifest_id)
    assert new is not None and old is not None
    assert new.version == 2 and old.lifecycle == ManifestLifecycle.SUPERSEDED
    semantic = next(group for group in new.groups if group.kind == "SEMANTIC_ARTIFACTS")
    assert h(f"{requirement}:v2") in {entry.artifact_id for entry in semantic.entries}
    head = memory.publication.get_head(ORG, new.scope_key)
    assert head is not None and head.manifest_id == second.manifest_id


def test_failed_document_is_omitted_and_failed_run_publishes_nothing() -> None:
    good, bad = make_doc("good"), make_doc("bad")
    assert bad.chunks is not None
    broken = replace(bad, chunks=replace(bad.chunks, current=False))
    memory = InMemoryUnitOfWork()
    result = EvaluateRunQuality(lambda: memory, Reader(make_run(good, broken)))(command())
    manifest = memory.publication.get_manifest(ORG, result.manifest_id)
    assert manifest is not None
    assert {
        item.target_id for item in manifest.omissions if item.reason_code == "UNIT_QUALITY_FAILED"
    } == {"bad"}
    memory = InMemoryUnitOfWork()
    only_bad = EvaluateRunQuality(lambda: memory, Reader(make_run(broken)))(command())
    assert only_bad.gate == "FAIL" and only_bad.manifest_id is None
