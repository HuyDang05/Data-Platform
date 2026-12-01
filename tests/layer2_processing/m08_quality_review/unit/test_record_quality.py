"""Thesis M08 over record collections (Mongo) and cross-source references."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from data_platform.layer2_processing.m08_quality_review.application.quality_rules import (
    evaluate_document,
)
from data_platform.layer2_processing.m08_quality_review.application.run_quality import (
    EvaluateRunQuality,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db import InMemoryUnitOfWork
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    DocumentInputV1,
    EntityViewV1,
    EvidenceRefV1,
    OutputRefV1,
    RecordSetViewV1,
    RecordViewV1,
    RunQualityInputV1,
    SemanticItemV1,
    SemanticViewV1,
)

from .test_run_quality import ORG, Reader, command, h, make_doc, make_run

RECORD_MODULES = ("L2-M02", "L2-M04", "L2-M05", "L2-M06")
KINDS = {
    "L2-M02": "RAW_ENVELOPE_COLLECTION",
    "L2-M04": "NORMALIZATION_BATCH",
    "L2-M05": "ENTITY_RESOLUTION_BATCH",
    "L2-M06": "SEMANTIC_BATCH",
}


def ref(owner: str, kind: str, object_id: str, role: str) -> EvidenceRefV1:
    return EvidenceRefV1(owner, kind, object_id, h(object_id), role)


def item(name: str, kind: str, **values: Any) -> SemanticItemV1:
    return SemanticItemV1(
        artifact_id=h(f"art:{name}"),
        logical_id=h(f"logical:{name}"),
        version=1,
        artifact_kind=kind,
        checksum=h(f"sum:{name}"),
        disposition="ACCEPTED",
        acceptance_basis="MACHINE",
        decision_score_bp=10_000,
        support_coverage_bp=10_000,
        **values,
    )


def make_records(asset: str = "tickets", *, minutes: int = 95) -> DocumentInputV1:
    outputs = tuple(
        OutputRefV1(
            f"{asset}:{module}", module, KINDS[module], h(f"{asset}:{module}")[:32], 1, h(module)
        )
        for module in RECORD_MODULES
    )
    ticket = RecordViewV1(
        "r1",
        h("r1"),
        False,
        "COMPLETE",
        values={
            "/created_at": "2026-01-01T09:00:00+00:00",
            "/first_response_at": "2026-01-01T10:35:00+00:00",
            "/priority": "HIGH",
        },
    )
    customer = RecordViewV1("r2", h("r2"), False, "COMPLETE", values={"/code": "QH-CUST-1"})
    value = item(
        f"{asset}:minutes",
        "ENRICHMENT_VALUE",
        semantic_key="ticket.first_response_minutes",
        evidence=(ref("L2-M04", "NORMALIZED_OUTPUT", "r1", "PRIMARY"),),
        subjects=(ref("L2-M05", "ENTITY_SNAPSHOT", "ent-ticket", "SUBJECT"),),
        payload_value=minutes,
        derivation_formula="MINUTES(/first_response_at - /created_at)",
    )
    sla = item(
        f"{asset}:sla",
        "DERIVED_ASSESSMENT",
        semantic_key="ticket.first_response_sla",
        evidence=(ref("L2-M04", "NORMALIZED_OUTPUT", "r1", "PRIMARY"),),
        subjects=(ref("L2-M05", "ENTITY_SNAPSHOT", "ent-ticket", "SUBJECT"),),
        payload_value={
            "conclusion": "BREACHED",
            "minutes": 95,
            "priority": "HIGH",
            "threshold_minutes": 60,
        },
        conclusion_code="BREACHED",
        fact_ids=(h(f"art:{asset}:minutes"),),
    )
    count = item(
        f"{asset}:count",
        "ENRICHMENT_VALUE",
        semantic_key="customer.ticket_count",
        evidence=(
            ref("L2-M05", "ENTITY_SNAPSHOT", "ent-cust", "PRIMARY"),
            ref("L2-M05", "ENTITY_RELATION", "rel-raised", "CORROBORATING"),
        ),
        subjects=(ref("L2-M05", "ENTITY_SNAPSHOT", "ent-cust", "SUBJECT"),),
        payload_value=1,
        derivation_formula="COUNT(RAISED_BY IN)",
    )
    relation = item(
        f"{asset}:raised-by",
        "RELATIONSHIP_CLAIM",
        semantic_key="relation.raised_by",
        evidence=(ref("L2-M05", "ENTITY_RELATION", "rel-raised", "PRIMARY"),),
        subjects=(
            ref("L2-M05", "ENTITY_SNAPSHOT", "ent-ticket", "SUBJECT"),
            ref("L2-M05", "ENTITY_SNAPSHOT", "ent-cust", "OBJECT"),
        ),
    )
    own = {key: h(key) for key in ("ent-ticket", "ent-cust", "rel-raised")}
    return DocumentInputV1(
        asset_id=asset,
        display_name=asset,
        mime_type="application/json",
        outputs=outputs,
        unit_kind="RECORDS",
        expected_modules=RECORD_MODULES,
        records=RecordSetViewV1(
            outputs[1].artifact_id, outputs[1].checksum, True, None, {"r1": ticket, "r2": customer}
        ),
        entities=EntityViewV1(
            outputs[2].artifact_id,
            outputs[2].checksum,
            True,
            None,
            2,
            2,
            1,
            0,
            own,
            batch_ids=frozenset(own),
            member_outputs={"r1": h("r1"), "r2": h("r2")},
        ),
        semantics=SemanticViewV1(
            outputs[3].artifact_id,
            outputs[3].checksum,
            True,
            None,
            {"accepted": 4},
            (value, sla, count, relation),
        ),
    )


def records_run(*units: DocumentInputV1, root: str = "mongo-root") -> RunQualityInputV1:
    return replace(make_run(*units), root_run_id=root, embedding_sets=())


def test_record_collection_is_judged_and_published() -> None:
    memory = InMemoryUnitOfWork()
    result = EvaluateRunQuality(lambda: memory, Reader(records_run(make_records())))(command())

    assert result.gate == "PASS" and result.completeness == "COMPLETE"
    manifest = memory.publication.get_manifest(ORG, result.manifest_id)
    assert manifest is not None
    assert {group.kind: len(group.entries) for group in manifest.groups if group.entries} == {
        "NORMALIZED_RECORDS": 1,
        "ENTITY_RESOLUTION": 1,
        "SEMANTIC_ARTIFACTS": 4,
    }
    report = memory.records.get("quality_reports", ORG, result.report_id)
    assert report is not None
    (unit,) = report.body["documents"]
    assert unit["unit_kind"] == "RECORDS" and unit["by_processor"] == {"RULE": {"ACCEPTED": 4}}
    assert unit["statuses"]["QR-009"] == "NOT_APPLICABLE"  # M07 is documents-only
    assert unit["statuses"]["QR-018"] == "PASS"
    assert report.body["input"]["record_collections"] == 1
    index = memory.records.get("published_objects", ORG, "published-objects:run-lineage:mongo-root")
    assert index is not None and {"ent-cust", "rel-raised"} <= set(index.body["objects"])


def test_recomputed_values_catch_a_wrong_minutes_value() -> None:
    results = {
        outcome.rule_id: outcome
        for outcome in evaluate_document(make_records(minutes=96), embedding_sets=(), reviews={})
    }
    assert results["QR-018"].status == "FAIL"
    assert results["QR-018"].measures == {
        "minutes": 1,
        "assessment": 1,
        "count": 1,
        "unverified_formulas": 0,
    }
    memory = InMemoryUnitOfWork()
    result = EvaluateRunQuality(lambda: memory, Reader(records_run(make_records(minutes=96))))(
        command()
    )
    assert result.gate == "FAIL" and result.manifest_id is None


def test_cross_source_result_waits_for_the_source_manifest() -> None:
    doc = make_doc("note")
    assert doc.entities is not None and doc.semantics is not None
    mention = item(
        "mention",
        "RELATIONSHIP_CLAIM",
        semantic_key="relation.mentions",
        evidence=(ref("L2-M05", "ENTITY_RELATION", "rel-1", "PRIMARY"),),
        subjects=(
            ref("L2-M05", "ENTITY_SNAPSHOT", "ent-note", "SUBJECT"),
            ref("L2-M05", "ENTITY_SNAPSHOT", "ent-cust", "OBJECT"),  # a Mongo customer
        ),
    )
    linked = replace(
        doc,
        entities=replace(
            doc.entities,
            objects={**doc.entities.objects, "ent-note": h("ent-note"), "ent-cust": h("ent-cust")},
            batch_ids=frozenset({"rel-1", "ent-note"}),
            external_ids=frozenset({"ent-cust"}),
        ),
        semantics=replace(doc.semantics, items=(*doc.semantics.items, mention)),
    )
    memory = InMemoryUnitOfWork()
    evaluate = EvaluateRunQuality(lambda: memory, Reader(make_run(linked)))

    first = evaluate(command("file-1"))
    manifest = memory.publication.get_manifest(ORG, first.manifest_id)
    assert manifest is not None
    assert {(o.target_id, o.reason_code) for o in manifest.omissions} >= {
        (mention.artifact_id, "CROSS_SOURCE_PENDING")
    }
    report = memory.records.get("quality_reports", ORG, first.report_id)
    assert report is not None
    assert report.body["documents"][0]["statuses"]["QR-017"] == "WARN"
    assert report.body["documents"][0]["cross_source_pending"] == 1

    # The Mongo run publishes the customer; re-running M08 for the file run
    # now publishes the mention.
    EvaluateRunQuality(lambda: memory, Reader(records_run(make_records("customers"))))(
        command("mongo-1")
    )
    second = evaluate(command("file-2"))
    again = memory.publication.get_manifest(ORG, second.manifest_id)
    assert again is not None and again.version == 2
    assert "CROSS_SOURCE_PENDING" not in {o.reason_code for o in again.omissions}
    published = {e.artifact_id for g in again.groups for e in g.entries}
    assert mention.artifact_id in published


def test_result_depending_on_a_failed_unit_is_not_published() -> None:
    good = make_records("customers")
    broken = make_records("tickets-bad", minutes=96)  # fails QR-018
    assert broken.entities is not None and good.semantics is not None
    # The good unit's relation claim depends on an object only the failed unit holds.
    depends = item(
        "depends",
        "RELATIONSHIP_CLAIM",
        semantic_key="relation.raised_by",
        evidence=(ref("L2-M05", "ENTITY_RELATION", "rel-bad", "PRIMARY"),),
        subjects=(ref("L2-M05", "ENTITY_SNAPSHOT", "ent-cust", "SUBJECT"),),
    )
    broken = replace(
        broken,
        entities=replace(
            broken.entities,
            objects={**broken.entities.objects, "rel-bad": h("rel-bad")},
            batch_ids=frozenset({"rel-bad"}),
        ),
    )
    good = replace(
        good,
        entities=replace(
            good.entities,  # type: ignore[arg-type]
            objects={**good.entities.objects, "rel-bad": h("rel-bad")},  # type: ignore[union-attr]
        ),
        semantics=replace(good.semantics, items=(*good.semantics.items, depends)),
    )
    memory = InMemoryUnitOfWork()
    result = EvaluateRunQuality(lambda: memory, Reader(records_run(good, broken)))(command())
    manifest = memory.publication.get_manifest(ORG, result.manifest_id)
    assert manifest is not None
    reasons = {(o.target_id, o.reason_code) for o in manifest.omissions}
    assert (depends.artifact_id, "DEPENDENCY_QUALITY_FAILED") in reasons
    assert ("tickets-bad", "UNIT_QUALITY_FAILED") in reasons


def test_progress_is_recorded_while_running_and_closed_at_the_end() -> None:
    from data_platform.layer2_processing.m08_quality_review.application.run_quality import (
        ThesisQualityQueries,
        progress_percent,
    )

    memory = InMemoryUnitOfWork()
    run_command = command("progress-1")
    seen: list[dict[str, Any]] = []

    class Spy(Reader):
        def __call__(self, cmd: Any, *, heartbeat: Any = None, progress: Any = None) -> Any:
            progress("READ_M05", 3, 10)
            record = memory.records.get("progress", ORG, f"progress:{cmd.run_id}")
            seen.append(dict(record.body))
            return self.run

    result = EvaluateRunQuality(lambda: memory, Spy(records_run(make_records())))(run_command)

    assert seen[0]["state"] == "RUNNING" and seen[0]["phase"] == "READ_M05"
    assert seen[0]["percent"] == progress_percent("READ_M05", 3, 10) > 0
    final = ThesisQualityQueries(lambda: memory).progress(ORG, str(run_command.run_id))
    assert final is not None and final["state"] == "SUCCEEDED" and final["percent"] == 100
    assert final["gate"] == result.gate

    class Broken(Reader):
        def __call__(self, cmd: Any, *, heartbeat: Any = None, progress: Any = None) -> Any:
            raise ConnectionError("database gone")

    failing = command("progress-2")
    with pytest.raises(ConnectionError):
        EvaluateRunQuality(lambda: memory, Broken(records_run()))(failing)
    failed = ThesisQualityQueries(lambda: memory).progress(ORG, str(failing.run_id))
    assert failed is not None and failed["state"] == "FAILED"
    assert "database gone" in failed["error"]
