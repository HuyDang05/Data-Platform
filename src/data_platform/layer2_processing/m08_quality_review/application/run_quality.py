"""Thesis M08 workflow: evaluate one run, publish its accepted view, review M06.

``EvaluateRunQuality`` (one M01 ``run:quality`` step):

1. idempotency - an evaluation recorded for the step effect key is returned;
2. read the exact producer outputs of the run through the input port (public
   readers only) and verify the RUN_OUTPUT_SET binding;
3. take in M06 REVIEW_REQUIRED artifacts as review requirements + tasks
   (deduplicated by artifact id; its own short transaction);
4. run the deterministic rule bundle per document and per run, score QUALITY-1
   and decide each document gate and the run gate;
5. compose the accepted-view manifest: exact references (id, version, checksum)
   to the owners' outputs that passed, pending reviews and failed documents as
   omissions (completeness PARTIAL), and in ONE transaction write report, rule
   results, manifest, head (CAS), superseded predecessor, audit and outbox.

Publication means "M08 holds an immutable manifest of exact owner references
and a current head"; nothing is copied out of the owner modules.

``ThesisReviewService``: APPROVE / REJECT decisions (claim + decide under a
lease), dispatch to the owner (M06) by an exact outcome, and reconciliation of
the owner receipt into the effect (PENDING -> APPLIED / FAILED).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m08_quality_review.application.durable_review import (
    DurableReviewService,
)
from data_platform.layer2_processing.m08_quality_review.application.quality_rules import (
    BUNDLE,
    DESCRIPTIONS,
    RULES,
    SCOPES,
    ReviewStateV1,
    RuleOutcome,
    cross_source_pending,
    evaluate_document,
    evaluate_run,
    m05_references,
    processor_counts,
    qr016_manifest,
    run_context,
)
from data_platform.layer2_processing.m08_quality_review.domain.artifacts import (
    ArtifactEntry,
    ArtifactGroup,
    Omission,
)
from data_platform.layer2_processing.m08_quality_review.domain.decisions import ReviewDecision
from data_platform.layer2_processing.m08_quality_review.domain.effects import OwnerReceipt
from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.domain.lifecycle import ManifestHead
from data_platform.layer2_processing.m08_quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2_processing.m08_quality_review.domain.quality import (
    GateDecision,
    decide_gate,
)
from data_platform.layer2_processing.m08_quality_review.domain.records import JsonRecord
from data_platform.layer2_processing.m08_quality_review.domain.results import RuleStatus
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask, TaskState
from data_platform.layer2_processing.m08_quality_review.domain.rules import WaiverPolicy
from data_platform.layer2_processing.m08_quality_review.domain.scoring import score_group
from data_platform.layer2_processing.m08_quality_review.ports.persistence import OutboxRecord
from data_platform.layer2_processing.m08_quality_review.ports.run_quality import (
    OwnerReviewApplierPort,
    RunInputReaderPort,
    ThesisUnitOfWorkFactory,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.review import (
    ReviewOutcomeV1,
    ReviewRunBindingV1,
    ReviewTargetV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.run_quality import (
    DocumentInputV1,
    QualityRunCommandV1,
    QualityRunResultV1,
    RunQualityInputV1,
    SemanticItemV1,
)

FAIL_BELOW_BP = 8000
PASS_FROM_BP = 9500
REVIEW_DUE = timedelta(days=30)
REVIEW_ROLE = "REVIEWER"
PUBLISHED_OBJECTS = "published_objects"
#: Manifest group of a unit's M04 output, by unit kind.
M04_GROUP = {"DOCUMENT": "NORMALIZED_TEXT", "RECORDS": "NORMALIZED_RECORDS"}


def scope_key(root_run_id: str) -> str:
    return f"run-lineage:{root_run_id}"


def published_identity(scope: str) -> str:
    return f"published-objects:{scope}"


def _record_type() -> type[JsonRecord]:
    return JsonRecord


def digest(domain: str, material: Any) -> str:
    return sha256(
        json.dumps([domain, material], sort_keys=True, separators=(",", ":"), default=str).encode()
    ).hexdigest()


def manifest_content_key(manifest: ArtifactManifest) -> str:
    """Identity of a manifest's *content* (everything but version/lifecycle)."""
    return digest(
        "m08-manifest-content",
        {
            "scope": manifest.scope_key,
            "groups": [
                [
                    group.kind,
                    sorted(
                        [entry.logical_id, entry.artifact_id, entry.version, entry.checksum]
                        for entry in group.entries
                    ),
                ]
                for group in sorted(manifest.groups, key=lambda item: item.kind)
            ],
            "omissions": sorted(
                [item.group_kind, item.target_id, item.reason_code, item.omitted_root]
                for item in manifest.omissions
            ),
            "quality": manifest.quality_report_id,
            "completeness": manifest.completeness,
        },
    )


PROGRESS = "progress"
#: Phases of one quality step in execution order with their share of the bar
#: (shares follow the measured durations of the real dry runs; they sum to 100).
PROGRESS_PHASES: tuple[tuple[str, int], ...] = (
    ("READ_RUN", 2),
    ("READ_M07", 12),
    ("READ_M06", 18),
    ("READ_M06_BODIES", 15),
    ("READ_M05", 22),
    ("READ_M04", 21),
    ("INTAKE", 3),
    ("EVALUATE", 3),
    ("PUBLISH", 4),
)
_PHASE_START = {
    name: sum(weight for _name, weight in PROGRESS_PHASES[:index])
    for index, (name, _weight) in enumerate(PROGRESS_PHASES)
}
_PHASE_WEIGHT = dict(PROGRESS_PHASES)


def progress_identity(run_id: str) -> str:
    return f"progress:{run_id}"


def progress_percent(phase: str, done: int | None, total: int | None) -> int:
    if phase not in _PHASE_START:
        return 100 if phase == "DONE" else 0
    fraction = 0.0 if not total else min(max((done or 0) / total, 0.0), 1.0)
    return min(99, int(_PHASE_START[phase] + _PHASE_WEIGHT[phase] * fraction))


class ProgressTracker:
    """Best-effort live progress of one quality step (never fails the step).

    One record per run, rewritten at most every ``interval`` seconds while the
    phase stays the same (every phase change is written at once).
    """

    def __init__(
        self,
        uow_factory: ThesisUnitOfWorkFactory,
        organization_id: str,
        run_id: str,
        effect_key: str,
        clock: Callable[[], datetime],
        *,
        interval_seconds: float = 3.0,
    ) -> None:
        self._uow_factory = uow_factory
        self._organization_id = organization_id
        self._run_id = run_id
        self._effect_key = effect_key
        self._clock = clock
        self._interval = interval_seconds
        self._started = clock()
        self._last_phase: str | None = None
        self._last_at: datetime | None = None

    def __call__(self, phase: str, done: int | None = None, total: int | None = None) -> None:
        now = self._clock()
        if (
            phase == self._last_phase
            and self._last_at is not None
            and (now - self._last_at).total_seconds() < self._interval
            and not (total and done == total)
        ):
            return
        self._last_phase, self._last_at = phase, now
        self._write("RUNNING", phase, done, total, now)

    def finish(self, state: str, *, gate: str | None = None, error: str | None = None) -> None:
        self._write(
            state,
            "DONE" if state == "SUCCEEDED" else "FAILED",
            None,
            None,
            self._clock(),
            gate=gate,
            error=error,
        )

    def _write(
        self,
        state: str,
        phase: str,
        done: int | None,
        total: int | None,
        now: datetime,
        *,
        gate: str | None = None,
        error: str | None = None,
    ) -> None:
        body = {
            "run_id": self._run_id,
            "effect_key": self._effect_key,
            "state": state,
            "phase": phase,
            "done": done,
            "total": total,
            "percent": 100 if state == "SUCCEEDED" else progress_percent(phase, done, total),
            "started_at": self._started.isoformat(),
            "updated_at": now.isoformat(),
            "elapsed_seconds": int((now - self._started).total_seconds()),
            "gate": gate,
            "error": error,
        }
        try:
            with self._uow_factory() as uow:
                uow.records.put(
                    PROGRESS,
                    self._organization_id,
                    progress_identity(self._run_id),
                    _record_type()("QUALITY_PROGRESS", body, state),
                    aggregate_id=PROGRESS,
                )
                uow.commit()
        except Exception:  # noqa: S110 - progress is informational only
            pass


def _semantic_reviews(records: list[tuple[str, Any]]) -> dict[str, ReviewStateV1]:
    reviews: dict[str, ReviewStateV1] = {}
    for identity, record in records:
        body = record.body
        if body.get("action") in {"APPROVE", "REJECT"}:
            reviews[identity] = ReviewStateV1(
                action=str(body["action"]),
                effect_state=str(body.get("effect_state") or "PENDING"),
                result_artifact_id=body.get("result_artifact_id"),
                result_checksum=body.get("result_checksum"),
            )
    return reviews


class EvaluateRunQuality:
    def __init__(
        self,
        uow_factory: ThesisUnitOfWorkFactory,
        reader: RunInputReaderPort,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._reader = reader
        self._clock = clock or (lambda: datetime.now(UTC))

    # -- entry point ---------------------------------------------------------------
    def __call__(
        self, command: QualityRunCommandV1, *, heartbeat: Callable[[], None] | None = None
    ) -> QualityRunResultV1:
        beat = heartbeat or (lambda: None)
        organization_id = command.organization_id
        with self._uow_factory() as uow:
            recorded = uow.records.get("evaluation_sessions", organization_id, command.effect_key)
        if recorded is not None:
            return self._result(recorded.body, created=False)
        progress = ProgressTracker(
            self._uow_factory,
            organization_id,
            str(command.run_id),
            command.effect_key,
            self._clock,
        )
        progress("READ_RUN")
        try:
            run = self._reader(command, heartbeat=beat, progress=progress)
            beat()
            progress("INTAKE")
            reviews = self.intake(run)
            beat()
            progress("EVALUATE")
            published = self.published_objects(organization_id, exclude=scope_key(run.root_run_id))
            evaluation = self.evaluate(run, reviews, published)
            progress("PUBLISH")
            result = self._persist(command, run, reviews, evaluation)
        except Exception as exc:
            progress.finish("FAILED", error=f"{type(exc).__name__}: {str(exc)[:200]}")
            raise
        progress.finish("SUCCEEDED", gate=result.gate)
        return result

    def published_objects(self, organization_id: str, *, exclude: str) -> dict[str, str]:
        """M05 object id -> scope of every *other* run's current published manifest."""
        with self._uow_factory() as uow:
            rows = uow.records.list(
                PUBLISHED_OBJECTS, organization_id, aggregate_id=PUBLISHED_OBJECTS
            )
        found: dict[str, str] = {}
        for _identity, record in rows:
            scope = str(record.body.get("scope_key") or "")
            if not scope or scope == exclude:
                continue
            for object_id in record.body.get("objects") or ():
                found.setdefault(str(object_id), scope)
        return found

    # -- review intake -----------------------------------------------------------
    def intake(self, run: RunQualityInputV1) -> dict[str, ReviewStateV1]:
        """Open one review requirement + task per M06 REVIEW_REQUIRED artifact."""
        organization_id = run.organization_id
        record_type = _record_type()
        with self._uow_factory() as uow:
            existing = dict(uow.records.list("review_requirements", organization_id))
        now = self._clock()
        created = 0
        pending: list[tuple[DocumentInputV1, SemanticItemV1]] = [
            (doc, item)
            for doc in run.documents
            if doc.semantics is not None
            for item in doc.semantics.items
            if item.disposition == "REVIEW_REQUIRED" and item.artifact_id not in existing
        ]
        for start in range(0, len(pending), 50):
            with self._uow_factory() as uow:
                for doc, item in pending[start : start + 50]:
                    semantics = doc.semantics
                    if semantics is None:  # pragma: no cover - filtered above
                        continue
                    task_id = digest("m08-review-task", [organization_id, item.artifact_id])[:48]
                    body = {
                        "requirement_id": item.artifact_id,
                        "task_id": task_id,
                        "owner_module": "L2-M06",
                        "artifact_id": item.artifact_id,
                        "logical_id": item.logical_id,
                        "version": item.version,
                        "checksum": item.checksum,
                        "artifact_kind": item.artifact_kind,
                        "semantic_key": item.semantic_key,
                        "decision_score_bp": item.decision_score_bp,
                        "support_coverage_bp": item.support_coverage_bp,
                        "reason_codes": list(item.reason_codes),
                        "evidence": [
                            {"owner": ref.owner, "kind": ref.kind, "object_id": ref.object_id}
                            for ref in item.evidence
                        ],
                        "processors": list(item.processors),
                        "unit_kind": doc.unit_kind,
                        "asset_id": doc.asset_id,
                        "display_name": doc.display_name,
                        "batch_id": semantics.batch_id,
                        "batch_root": semantics.collection_root,
                        "batch_run_id": semantics.run_id,
                        "batch_step_id": semantics.step_id,
                        "batch_input_root": semantics.input_root,
                        "root_run_id": run.root_run_id,
                        "opened_at": now.isoformat(),
                        "action": None,
                        "effect_state": None,
                    }
                    uow.records.put(
                        "review_requirements",
                        organization_id,
                        item.artifact_id,
                        record_type("REVIEW_REQUIREMENT", body, "OPEN"),
                        aggregate_id=doc.asset_id,
                    )
                    if uow.quality_review.get_task(organization_id, task_id) is None:
                        uow.quality_review.save_task(
                            organization_id,
                            ReviewTask(
                                task_id=task_id,
                                target_id=item.artifact_id,
                                target_version=item.version,
                                generation=0,
                                required_role=REVIEW_ROLE,
                                due_at=now + REVIEW_DUE,
                                owner_module="L2-M06",
                                target_checksum=item.checksum,
                                root_run_id=run.root_run_id,
                                root_target_id=item.logical_id,
                            ),
                        )
                    created += 1
                uow.commit()
        with self._uow_factory() as uow:
            records = uow.records.list("review_requirements", organization_id)
        return _semantic_reviews(records)

    # -- rules and scores ----------------------------------------------------------
    def evaluate(
        self,
        run: RunQualityInputV1,
        reviews: Mapping[str, ReviewStateV1],
        published: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        documents: list[dict[str, Any]] = []
        outcomes: dict[str, tuple[RuleOutcome, ...]] = {}
        context = run_context(run, published)
        pending_cross: dict[str, dict[str, tuple[str, ...]]] = {}
        for doc in run.documents:
            results = evaluate_document(
                doc, embedding_sets=run.embedding_sets, reviews=reviews, context=context
            )
            pending_cross[doc.asset_id] = cross_source_pending(doc, context)[0]
            outcomes[doc.asset_id] = results
            scored = score_group(tuple(item.to_result() for item in results))
            semantic = next(item for item in results if item.rule_id == "QR-013").measures
            pending = int(semantic.get("pending", 0)) if isinstance(semantic, dict) else 0
            pending_effects = any(
                item.rule_id == "QR-015" and item.status == "FAIL" for item in results
            )
            gate = decide_gate(
                results=tuple(item.to_result() for item in results),
                content_score_bp=scored.group_score_bp,
                producer_accepted=pending == 0,
                pending_owner_effects=pending_effects,
            )
            documents.append(
                {
                    "asset_id": doc.asset_id,
                    "display_name": doc.display_name,
                    "unit_kind": doc.unit_kind,
                    "records": 0 if doc.records is None else len(doc.records.records),
                    "semantic_results": 0 if doc.semantics is None else len(doc.semantics.items),
                    "by_processor": processor_counts(doc),
                    "cross_source_pending": len(pending_cross[doc.asset_id]),
                    "score_bp": scored.group_score_bp,
                    "dimension_scores": {
                        key.value: value for key, value in scored.dimension_scores.items()
                    },
                    "gate": gate.decision.value,
                    "reasons": list(gate.reasons),
                    "statuses": {item.rule_id: item.status for item in results},
                    "failed_rules": [
                        item.rule_id for item in results if item.status in {"FAIL", "WARN"}
                    ],
                    "semantic": semantic,
                    "chunks": 0 if doc.chunks is None else len(doc.chunks.chunks),
                }
            )
        run_results = evaluate_run(run)
        run_scored = score_group(tuple(item.to_result() for item in run_results))
        run_blocked = [
            item.rule_id
            for item in run_results
            if item.status == "FAIL"
            and RULES[item.rule_id].blocking
            and RULES[item.rule_id].waiver_policy == WaiverPolicy.NEVER
        ]
        included = [item for item in documents if item["gate"] != GateDecision.FAIL.value]
        if run_blocked:
            run_gate, reasons = "FAIL", ["UNWAIVABLE_RUN_FAILURE", *run_blocked]
        elif not included:
            run_gate, reasons = "FAIL", ["NO_UNIT_PASSED"]
        elif any(item["gate"] != GateDecision.PASS.value for item in documents):
            run_gate = "REVIEW_REQUIRED"
            reasons = sorted(
                {
                    reason
                    for item in documents
                    if item["gate"] != "PASS"
                    for reason in item["reasons"]
                }
            )
        else:
            run_gate, reasons = "PASS", ["QUALITY_PASS"]
        scores = [int(item["score_bp"]) for item in included] + [run_scored.group_score_bp]
        all_outcomes = [item for results in outcomes.values() for item in results] + list(
            run_results
        )
        return {
            "documents": documents,
            "outcomes": outcomes,
            "run_results": run_results,
            "run_score_bp": run_scored.group_score_bp,
            "gate": run_gate,
            "reasons": reasons,
            "content_score_bp": min(scores) if scores else None,
            "mean_score_bp": (
                sum(int(item["score_bp"]) for item in documents) // len(documents)
                if documents
                else None
            ),
            "rule_summary": {
                rule_id: dict(
                    Counter(item.status for item in all_outcomes if item.rule_id == rule_id)
                )
                for rule_id in sorted(RULES)
                if rule_id != "QR-016"
            },
            "included": {item["asset_id"] for item in included},
            "published_m05": dict(context.published_m05),
            "cross_source_pending": pending_cross,
        }

    # -- manifest ----------------------------------------------------------------
    def compose(
        self,
        run: RunQualityInputV1,
        reviews: Mapping[str, ReviewStateV1],
        evaluation: dict[str, Any],
        report_id: str,
    ) -> tuple[ArtifactManifest, dict[str, str], dict[str, int]]:
        included: set[str] = evaluation["included"]
        published_m05: Mapping[str, str] = evaluation.get("published_m05") or {}
        groups: dict[str, list[ArtifactEntry]] = {
            "NORMALIZED_TEXT": [],
            "NORMALIZED_RECORDS": [],
            "ENTITY_RESOLUTION": [],
            "SEMANTIC_ARTIFACTS": [],
            "CHUNK_SETS": [],
            "EMBEDDING_SETS": [],
        }
        omissions: list[Omission] = []
        allowed: dict[str, str] = {}
        stats = Counter[str]()
        # M05 objects this run publishes (batches of passing units) vs. objects
        # of units that failed: a result is published only when every M05 object
        # it depends on is published - here, or by another run's manifest.
        own_all: set[str] = set()
        own_published: set[str] = set()
        for doc in run.documents:
            if doc.entities is not None:
                own_all.update(doc.entities.batch_ids)
                if doc.asset_id in included:
                    own_published.update(doc.entities.batch_ids)
        for doc in run.documents:
            unit = "documents" if doc.unit_kind == "DOCUMENT" else "record_collections"
            if doc.asset_id not in included:
                failed_groups: tuple[str, ...] = (
                    M04_GROUP[doc.unit_kind],
                    "ENTITY_RESOLUTION",
                    "SEMANTIC_ARTIFACTS",
                )
                if doc.unit_kind == "DOCUMENT":
                    failed_groups = (*failed_groups, "CHUNK_SETS")
                for group in failed_groups:
                    omissions.append(
                        Omission(group, doc.asset_id, "UNIT_QUALITY_FAILED", 1, "0" * 64)
                    )
                stats[f"{unit}_omitted"] += 1
                continue
            stats[f"{unit}_published"] += 1
            producer = {
                "L2-M04": M04_GROUP[doc.unit_kind],
                "L2-M05": "ENTITY_RESOLUTION",
                "L2-M07": "CHUNK_SETS",
            }
            for module, group in producer.items():
                output = doc.output(module)
                if output is None:
                    continue
                size = 0
                if module == "L2-M04" and doc.normalized is not None:
                    size = len(doc.normalized.elements)
                if module == "L2-M04" and doc.records is not None:
                    size = len(doc.records.records)
                if module == "L2-M05" and doc.entities is not None:
                    size = len(doc.entities.batch_ids)
                if module == "L2-M07" and doc.chunks is not None:
                    size = len(doc.chunks.chunks)
                groups[group].append(
                    ArtifactEntry(
                        logical_id=f"{module}:{doc.asset_id}",
                        artifact_id=output.artifact_id,
                        version=output.version,
                        group_kind=group,
                        checksum=output.checksum,
                        size_bytes=size,
                        producer_module=module,
                        accepted=True,
                        source_reference_ids=(doc.asset_id,),
                    )
                )
                allowed[output.artifact_id] = output.checksum
            for item in () if doc.semantics is None else doc.semantics.items:
                review = reviews.get(item.artifact_id)
                if item.disposition in {"ACCEPTED", "REVIEW_REQUIRED"}:
                    blocked = None
                    for ref in m05_references(item):
                        if ref.object_id in own_published:
                            continue
                        if ref.object_id in own_all:
                            blocked = "DEPENDENCY_QUALITY_FAILED"
                            break
                        if ref.object_id not in published_m05:
                            blocked = "CROSS_SOURCE_PENDING"
                    if blocked is not None:
                        omissions.append(
                            Omission(
                                "SEMANTIC_ARTIFACTS", item.artifact_id, blocked, 1, item.checksum
                            )
                        )
                        stats[f"semantic_{blocked.lower()}"] += 1
                        continue
                if item.disposition == "ACCEPTED":
                    artifact_id, version, checksum = item.artifact_id, item.version, item.checksum
                    stats["semantic_machine_accepted"] += 1
                elif (
                    item.disposition == "REVIEW_REQUIRED"
                    and review is not None
                    and review.effect_state == "APPLIED"
                ):
                    if review.action != "APPROVE":
                        stats["semantic_rejected_by_review"] += 1
                        continue
                    if review.result_artifact_id is None or review.result_checksum is None:
                        continue
                    artifact_id = review.result_artifact_id
                    version, checksum = item.version + 1, review.result_checksum
                    stats["semantic_human_accepted"] += 1
                elif item.disposition == "REVIEW_REQUIRED":
                    omissions.append(
                        Omission(
                            "SEMANTIC_ARTIFACTS",
                            item.artifact_id,
                            "REVIEW_PENDING",
                            1,
                            item.checksum,
                        )
                    )
                    stats["semantic_review_pending"] += 1
                    continue
                else:
                    stats["semantic_machine_rejected"] += 1
                    continue
                groups["SEMANTIC_ARTIFACTS"].append(
                    ArtifactEntry(
                        logical_id=item.logical_id,
                        artifact_id=artifact_id,
                        version=version,
                        group_kind="SEMANTIC_ARTIFACTS",
                        checksum=checksum,
                        size_bytes=0,
                        producer_module="L2-M06",
                        accepted=True,
                        evidence_reference_ids=tuple(ref.object_id for ref in item.evidence)[:32],
                        source_reference_ids=(doc.asset_id,),
                    )
                )
                allowed[artifact_id] = checksum
        for embedding in run.embedding_sets:
            groups["EMBEDDING_SETS"].append(
                ArtifactEntry(
                    logical_id=f"embedding-set:{embedding.kind}",
                    artifact_id=embedding.embedding_set_id,
                    version=1,
                    group_kind="EMBEDDING_SETS",
                    checksum=embedding.collection_root,
                    size_bytes=embedding.vector_count,
                    producer_module="L2-M07",
                    accepted=True,
                )
            )
            allowed[embedding.embedding_set_id] = embedding.collection_root
        artifact_groups = tuple(
            ArtifactGroup(kind=kind, required=False, applicable=True, entries=tuple(entries))
            for kind, entries in groups.items()
        )
        scope = scope_key(run.root_run_id)
        lineage_root = digest(
            "m08-lineage",
            {
                "root_run_id": run.root_run_id,
                "output_set": run.expected_output_set_checksum,
                "report": report_id,
            },
        )
        draft = ArtifactManifest(
            manifest_id="pending",
            logical_id=f"m08-accepted-view:{run.root_run_id}",
            version=1,
            organization_id=run.organization_id,
            root_run_id=run.root_run_id,
            generation=0,
            scope_key=scope,
            groups=artifact_groups,
            omissions=tuple(sorted(omissions, key=lambda item: (item.group_kind, item.target_id))),
            quality_report_id=report_id,
            lineage_root=lineage_root,
            completeness="PARTIAL" if omissions else "COMPLETE",
            workflow_snapshot_id=run.snapshot_id,
            input_root=run.expected_output_set_checksum,
            policy_root=BUNDLE.checksum,
        )
        stats["entries"] = sum(len(entries) for entries in groups.values())
        stats["omissions"] = len(omissions)
        return draft, allowed, dict(stats)

    # -- persistence --------------------------------------------------------------
    def _persist(
        self,
        command: QualityRunCommandV1,
        run: RunQualityInputV1,
        reviews: Mapping[str, ReviewStateV1],
        evaluation: dict[str, Any],
    ) -> QualityRunResultV1:
        organization_id = run.organization_id
        record_type = _record_type()
        outcome_material = {
            asset: [item.as_dict() for item in results]
            for asset, results in sorted(evaluation["outcomes"].items())
        }
        run_material = [item.as_dict() for item in evaluation["run_results"]]
        report_id = digest(
            "m08-quality-report",
            {
                "root_run_id": run.root_run_id,
                "bundle": BUNDLE.checksum,
                "documents": outcome_material,
                "run": run_material,
            },
        )[:48]
        now = self._clock()
        manifest: ArtifactManifest | None = None
        manifest_stats: dict[str, int] = {}
        receipt_rules: list[dict[str, Any]] = []
        with self._uow_factory() as uow:
            if evaluation["gate"] != "FAIL":
                draft, allowed, manifest_stats = self.compose(run, reviews, evaluation, report_id)
                head = uow.publication.get_head(organization_id, draft.scope_key)
                prior = (
                    None
                    if head is None or head.manifest_id is None
                    else uow.publication.get_manifest(organization_id, head.manifest_id)
                )
                if prior is not None and manifest_content_key(prior) == manifest_content_key(
                    replace(draft, manifest_id=prior.manifest_id, version=prior.version)
                ):
                    manifest = prior
                else:
                    version = 1 if prior is None else prior.version + 1
                    manifest_id = str(
                        UUID(hex=digest("m08-manifest-id", [draft.scope_key, version])[:32])
                    )
                    manifest = (
                        replace(draft, manifest_id=manifest_id, version=version)
                        .transition(ManifestLifecycle.COMMITTING)
                        .transition(ManifestLifecycle.PUBLISHED)
                    )
                    uow.publication.save_manifest(manifest)
                    if prior is not None and prior.lifecycle == ManifestLifecycle.PUBLISHED:
                        uow.publication.save_manifest(
                            prior.transition(ManifestLifecycle.SUPERSEDED)
                        )
                    if head is None:
                        uow.publication.save_head(
                            ManifestHead(organization_id, draft.scope_key, manifest_id, 1)
                        )
                        head = ManifestHead(organization_id, draft.scope_key, manifest_id, 1)
                    else:
                        advanced = head.advance(manifest_id, head.revision)
                        uow.publication.save_head(advanced, expected_revision=head.revision)
                        head = advanced
                    uow.messaging.add_outbox(
                        organization_id,
                        OutboxRecord(
                            event_id=digest("m08-manifest-published", [manifest_id])[:64],
                            aggregate_id=draft.scope_key[:128],
                            event_type="layer2.artifact-manifest.published.v1",
                            payload_ref=f"m08-manifest://{manifest_id}",
                            payload={
                                "manifest_id": manifest_id,
                                "version": version,
                                "checksum": manifest.content_checksum,
                                "completeness": manifest.completeness,
                                "superseded": None if prior is None else prior.manifest_id,
                            },
                        ),
                    )
                entries = [
                    (group.kind, entry.artifact_id, entry.checksum)
                    for group in manifest.groups
                    for entry in group.entries
                ]
                receipt = qr016_manifest(
                    entries=entries,
                    allowed=allowed,
                    manifest_checksum=manifest.content_checksum,
                    recomputed_checksum=replace(manifest).content_checksum,
                    head_manifest_id=None if head is None else head.manifest_id,
                    manifest_id=manifest.manifest_id,
                )
                receipt_rules.append(receipt.as_dict())
                if receipt.status == RuleStatus.FAIL.value:  # pragma: no cover - integrity guard
                    raise ConflictError("L2-M08-MANIFEST-INTEGRITY")
                self._index_published_objects(uow, run, evaluation, manifest)
            result = {
                "organization_id": organization_id,
                "report_id": report_id,
                "gate": evaluation["gate"],
                "content_score_bp": evaluation["content_score_bp"],
                "manifest_id": None if manifest is None else manifest.manifest_id,
                "manifest_checksum": None if manifest is None else manifest.content_checksum,
                "manifest_version": None if manifest is None else manifest.version,
                "completeness": None if manifest is None else manifest.completeness,
                "reason_code": "L2-M08-QUALITY-GATE-FAILED"
                if evaluation["gate"] == "FAIL"
                else None,
                "run_id": run.run_id,
                "root_run_id": run.root_run_id,
                "step_run_id": str(command.step_run_id),
                "evaluated_at": now.isoformat(),
            }
            report = {
                **result,
                "snapshot_id": run.snapshot_id,
                "policy_id": run.policy_id,
                "bundle": {
                    "id": BUNDLE.bundle_id,
                    "checksum": BUNDLE.checksum,
                    "rules": [
                        {
                            "rule_id": rule.rule_id,
                            "dimension": rule.dimension.value,
                            "blocking": rule.blocking,
                            "waiver_policy": rule.waiver_policy.value,
                            "weight": rule.weight,
                            "scope": SCOPES[rule.rule_id],
                            "description": DESCRIPTIONS[rule.rule_id],
                        }
                        for rule in BUNDLE.rules
                    ],
                },
                "thresholds": {"fail_below_bp": FAIL_BELOW_BP, "pass_from_bp": PASS_FROM_BP},
                "reasons": evaluation["reasons"],
                "mean_score_bp": evaluation["mean_score_bp"],
                "run_score_bp": evaluation["run_score_bp"],
                "documents": evaluation["documents"],
                "document_gates": dict(Counter(item["gate"] for item in evaluation["documents"])),
                "run_rules": run_material,
                "receipt_rules": receipt_rules,
                "rule_summary": evaluation["rule_summary"],
                "manifest_stats": manifest_stats,
                "input": {
                    "output_set_checksum": run.expected_output_set_checksum,
                    "documents": sum(1 for doc in run.documents if doc.unit_kind == "DOCUMENT"),
                    "record_collections": sum(
                        1 for doc in run.documents if doc.unit_kind == "RECORDS"
                    ),
                    "records": sum(
                        len(doc.records.records) for doc in run.documents if doc.records is not None
                    ),
                    "semantic_results": sum(
                        len(doc.semantics.items)
                        for doc in run.documents
                        if doc.semantics is not None
                    ),
                    "cross_source_references_available": len(evaluation.get("published_m05") or {}),
                    "other_assets": len(run.other_assets),
                    "embedding_sets": [
                        {
                            "kind": item.kind,
                            "embedding_set_id": item.embedding_set_id,
                            "execution_kind": item.execution_kind,
                            "dimension": item.dimension,
                            "vector_count": item.vector_count,
                        }
                        for item in run.embedding_sets
                    ],
                },
            }
            uow.records.put(
                "quality_reports",
                organization_id,
                report_id,
                record_type("QUALITY_REPORT", report, evaluation["gate"]),
                aggregate_id=run.root_run_id,
            )
            for asset, results in outcome_material.items():
                uow.records.put(
                    "rule_results",
                    organization_id,
                    f"{report_id}:{asset}",
                    record_type("DOCUMENT_RULE_RESULTS", {"asset_id": asset, "results": results}),
                    aggregate_id=report_id,
                )
            uow.records.put(
                "audit_log",
                organization_id,
                digest("m08-audit", [command.effect_key, report_id])[:64],
                record_type(
                    "QUALITY_EVALUATED",
                    {
                        "effect_key": command.effect_key,
                        "run_id": run.run_id,
                        "report_id": report_id,
                        "gate": evaluation["gate"],
                        "manifest_id": result["manifest_id"],
                        "at": now.isoformat(),
                    },
                ),
                aggregate_id=run.root_run_id,
            )
            uow.records.put(
                "evaluation_sessions",
                organization_id,
                command.effect_key,
                record_type("QUALITY_EVALUATION", result, evaluation["gate"]),
                aggregate_id=run.run_id,
            )
            uow.commit()
        return self._result(result, created=True)

    @staticmethod
    def _index_published_objects(
        uow: Any,
        run: RunQualityInputV1,
        evaluation: Mapping[str, Any],
        manifest: ArtifactManifest,
    ) -> None:
        """Record which M05 objects the current manifest of this scope publishes."""
        identity = published_identity(manifest.scope_key)
        current = uow.records.get(PUBLISHED_OBJECTS, run.organization_id, identity)
        if current is not None and current.body.get("manifest_id") == manifest.manifest_id:
            return
        included: set[str] = evaluation["included"]
        objects = sorted(
            {
                object_id
                for doc in run.documents
                if doc.asset_id in included and doc.entities is not None
                for object_id in doc.entities.batch_ids
            }
        )
        uow.records.put(
            PUBLISHED_OBJECTS,
            run.organization_id,
            identity,
            _record_type()(
                "PUBLISHED_M05_OBJECTS",
                {
                    "scope_key": manifest.scope_key,
                    "root_run_id": run.root_run_id,
                    "manifest_id": manifest.manifest_id,
                    "manifest_version": manifest.version,
                    "objects": objects,
                },
            ),
            aggregate_id=PUBLISHED_OBJECTS,
        )

    @staticmethod
    def _result(body: dict[str, Any], *, created: bool) -> QualityRunResultV1:
        return QualityRunResultV1(
            organization_id=str(body["organization_id"]),
            report_id=str(body["report_id"]),
            gate=body["gate"],
            content_score_bp=body.get("content_score_bp"),
            manifest_id=body.get("manifest_id"),
            manifest_checksum=body.get("manifest_checksum"),
            completeness=body.get("completeness"),
            reason_code=body.get("reason_code"),
            created=created,
        )


class ThesisReviewService:
    """APPROVE / REJECT of M06 review requirements with an exact owner effect."""

    def __init__(
        self,
        uow_factory: ThesisUnitOfWorkFactory,
        owner: OwnerReviewApplierPort | None,
        *,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._owner = owner
        self._clock = clock or (lambda: datetime.now(UTC))
        self._durable = DurableReviewService(uow_factory)

    def decide(
        self,
        organization_id: str,
        requirement_id: str,
        *,
        action: str,
        reason: str,
        actor_id: str,
    ) -> dict[str, Any]:
        if action not in {"APPROVE", "REJECT"}:
            raise ValueError("L2-M08-ACTION-NOT-SUPPORTED")
        reason = reason.strip()
        if not 3 <= len(reason) <= 500:
            raise ValueError("L2-M08-REASON-REQUIRED")
        with self._uow_factory() as uow:
            requirement = uow.records.get("review_requirements", organization_id, requirement_id)
        if requirement is None:
            raise KeyError(requirement_id)
        body = dict(requirement.body)
        if body.get("action") is not None:
            if body["action"] != action:
                raise ConflictError("L2-M08-REVIEW-ALREADY-DECIDED")
            if body.get("effect_state") != "APPLIED":
                return self.reconcile(organization_id, requirement_id)
            return body
        task_id = str(body["task_id"])
        task = self._durable.get_task(organization_id, task_id)
        if task is None:
            raise KeyError(task_id)
        lease_id = digest("m08-lease", [task_id, actor_id, task.version])[:48]
        if task.state == TaskState.OPEN:
            task = self._durable.claim(organization_id, task_id, actor_id, lease_id, task.version)
        elif task.state != TaskState.CLAIMED or task.claimant_id != actor_id:
            raise ConflictError("L2-M08-REVIEW-TASK-NOT-OPEN")
        else:
            lease_id = str(task.lease_id)
        decision_id = digest("m08-decision", [organization_id, task_id, action])[:48]
        input_binding = digest(
            "m08-review-binding", [body["artifact_id"], body["version"], body["checksum"]]
        )
        decision = ReviewDecision(
            decision_id=decision_id,
            task_id=task_id,
            action=action,
            reason_code=reason[:128],
            request_hash=digest("m08-decision-request", [task_id, action, reason, actor_id]),
            actor_id=actor_id,
        )
        self._durable.submit_decision(
            organization_id,
            task_id=task_id,
            decision=decision,
            claimant=actor_id,
            lease_id=lease_id,
            expected_version=task.version,
            expected_target_version=task.target_version,
            expected_generation=task.generation,
            input_binding_hash=input_binding,
        )
        now = self._clock()
        body.update(
            {
                "action": action,
                "reason": reason,
                "actor_id": actor_id,
                "decided_at": now.isoformat(),
                "decision_id": decision_id,
                "input_binding": input_binding,
                "effect_state": "PENDING",
            }
        )
        with self._uow_factory() as uow:
            uow.records.put(
                "review_requirements",
                organization_id,
                requirement_id,
                _record_type()("REVIEW_REQUIREMENT", body, "DECIDED"),
                aggregate_id=str(body.get("asset_id") or ""),
            )
            uow.commit()
        return self.reconcile(organization_id, requirement_id)

    def outcome(self, organization_id: str, body: Mapping[str, Any]) -> ReviewOutcomeV1:
        decided_at = datetime.fromisoformat(str(body["decided_at"]))
        material = [body["decision_id"], body["artifact_id"], body["action"], body["actor_id"]]
        return ReviewOutcomeV1(
            organization_id=organization_id,
            outcome_id=str(body["decision_id"]),
            requirement_id=str(body["requirement_id"]),
            target=ReviewTargetV1(
                organization_id=organization_id,
                owner="L2-M06",
                kind=str(body.get("artifact_kind") or "SEMANTIC_ARTIFACT")[:64],
                object_id=str(body["artifact_id"]),
                version=int(body["version"]),
                checksum=str(body["checksum"]),
            ),
            binding=ReviewRunBindingV1(
                run_id=UUID(str(body.get("batch_run_id") or body["root_run_id"])),
                step_id=UUID(
                    str(
                        body.get("batch_step_id") or body.get("batch_run_id") or body["root_run_id"]
                    )
                ),
                generation=0,
                input_root=str(body.get("batch_input_root") or body["batch_root"]),
                fencing_token=1,
            ),
            action="ACCEPT" if body["action"] == "APPROVE" else "REJECT",
            reviewer_ref=str(body["actor_id"])[:256],
            decided_at=decided_at,
            outcome_checksum=digest("m08-review-outcome", material),
        )

    def reconcile(self, organization_id: str, requirement_id: str) -> dict[str, Any]:
        """Dispatch (or re-query) the owner effect and record its exact receipt."""
        with self._uow_factory() as uow:
            requirement = uow.records.get("review_requirements", organization_id, requirement_id)
        if requirement is None:
            raise KeyError(requirement_id)
        body = dict(requirement.body)
        if body.get("action") is None or body.get("effect_state") == "APPLIED":
            return body
        if self._owner is None:
            raise RuntimeError("L2-M08-OWNER-NOT-COMPOSED")
        outcome = self.outcome(organization_id, body)
        receipt = self._owner.query(organization_id, outcome.outcome_id)
        if receipt is None:
            receipt = self._owner.apply(outcome, expected_root=str(body["batch_root"]))
        state = receipt.application_state
        with self._uow_factory() as uow:
            effect = uow.quality_review.get_effect(organization_id, outcome.outcome_id)
            if effect is not None:
                reconciled = effect.reconcile(
                    OwnerReceipt(
                        outcome_id=outcome.outcome_id,
                        old_target_id=effect.target_id,
                        result_id=receipt.result_object_id,
                        input_binding_hash=effect.input_binding_hash,
                        result_checksum=receipt.result_checksum or receipt.receipt_checksum,
                        application_state=state,
                    )
                )
                uow.quality_review.save_effect(organization_id, reconciled)
            body.update(
                {
                    "effect_state": "APPLIED"
                    if state in {"APPLIED", "DUPLICATE_REUSED"}
                    else "FAILED",
                    "receipt_state": state,
                    "result_artifact_id": receipt.result_object_id,
                    "result_checksum": receipt.result_checksum,
                    "applied_at": receipt.applied_at.isoformat(),
                }
            )
            uow.records.put(
                "review_requirements",
                organization_id,
                requirement_id,
                _record_type()("REVIEW_REQUIREMENT", body, "DECIDED"),
                aggregate_id=str(body.get("asset_id") or ""),
            )
            uow.commit()
        return body


class ThesisQualityQueries:
    """Read models for Layer 5 (reports, rule results, manifests, requirements)."""

    def __init__(self, uow_factory: ThesisUnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def evaluation(self, organization_id: str, effect_key: str) -> dict[str, Any] | None:
        with self._uow_factory() as uow:
            record = uow.records.get("evaluation_sessions", organization_id, effect_key)
        return None if record is None else dict(record.body)

    def evaluations_for_run(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        with self._uow_factory() as uow:
            rows = uow.records.list("evaluation_sessions", organization_id, aggregate_id=run_id)
        return [dict(record.body) for _identity, record in rows]

    def progress(self, organization_id: str, run_id: str) -> dict[str, Any] | None:
        """Live progress of the run's quality step (None before the step starts)."""
        with self._uow_factory() as uow:
            record = uow.records.get(PROGRESS, organization_id, progress_identity(run_id))
        return None if record is None else dict(record.body)

    def report(self, organization_id: str, report_id: str) -> dict[str, Any] | None:
        with self._uow_factory() as uow:
            record = uow.records.get("quality_reports", organization_id, report_id)
        return None if record is None else dict(record.body)

    def reports(self, organization_id: str) -> list[dict[str, Any]]:
        with self._uow_factory() as uow:
            rows = uow.records.list("quality_reports", organization_id)
        summaries = []
        for identity, record in rows:
            body = record.body
            summaries.append(
                {
                    key: body.get(key)
                    for key in (
                        "report_id",
                        "run_id",
                        "root_run_id",
                        "gate",
                        "content_score_bp",
                        "mean_score_bp",
                        "manifest_id",
                        "manifest_version",
                        "completeness",
                        "evaluated_at",
                        "document_gates",
                        "manifest_stats",
                    )
                }
                | {"report_id": identity}
            )
        return sorted(summaries, key=lambda item: str(item.get("evaluated_at")), reverse=True)

    def document_results(
        self, organization_id: str, report_id: str, asset_id: str
    ) -> dict[str, Any] | None:
        with self._uow_factory() as uow:
            record = uow.records.get("rule_results", organization_id, f"{report_id}:{asset_id}")
        return None if record is None else dict(record.body)

    def manifest(self, organization_id: str, manifest_id: str) -> ArtifactManifest | None:
        with self._uow_factory() as uow:
            return uow.publication.get_manifest(organization_id, manifest_id)  # type: ignore[no-any-return]

    def head(self, organization_id: str, scope_key: str) -> ManifestHead | None:
        with self._uow_factory() as uow:
            return uow.publication.get_head(organization_id, scope_key)  # type: ignore[no-any-return]

    def manifest_states(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, str]]:
        """manifest id -> (revision, lifecycle) from row columns; payloads stay encrypted."""
        with self._uow_factory() as uow:
            return uow.publication.manifest_states(organization_id, manifest_ids)  # type: ignore[no-any-return]

    def requirement(self, organization_id: str, requirement_id: str) -> dict[str, Any] | None:
        with self._uow_factory() as uow:
            record = uow.records.get("review_requirements", organization_id, requirement_id)
        return None if record is None else dict(record.body) | {"state": record.state}

    def requirements(self, organization_id: str) -> list[dict[str, Any]]:
        with self._uow_factory() as uow:
            rows = uow.records.list("review_requirements", organization_id)
        return [dict(record.body) | {"state": record.state} for _identity, record in rows]


__all__ = [
    "FAIL_BELOW_BP",
    "PASS_FROM_BP",
    "EvaluateRunQuality",
    "ThesisQualityQueries",
    "ThesisReviewService",
    "digest",
    "manifest_content_key",
]
