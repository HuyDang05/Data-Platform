"""Execute one M06 workflow step end to end (RULE_ONLY or model-assisted).

resolve exact inputs -> read the asset's M04 outputs and the M05 graph view ->
evaluate the approved rule pack -> version artifacts against their logical
heads -> persist payloads, artifacts and heads in bulk -> write both batch page
views -> seal the batch -> record the step effect.  Re-delivery of the same
command returns the recorded batch (idempotent by effect key).
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal, cast
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v2.references import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizedArtifactV1,
    NormalizedRecordV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    NormalizationBatchReadRequestV2,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.canonicalization import (
    collection_root,
    digest,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.errors import (
    SemanticDomainError,
    SemanticErrorCode,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.upstream import (
    EntityReaderPort,
    NormalizationReaderPort,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ConfidenceBreakdownV1,
    DerivedAssessmentV1,
    EnrichmentValueV1,
    EntityMentionV1,
    EvidenceBindingV1,
    ExactSemanticArtifactRefV1,
    ProtectedPayloadRefV1,
    RelationshipClaimV1,
    ReviewDispositionV1,
    SemanticArtifactKind,
    SemanticArtifactReadResponseV1,
    SemanticBatchPageV1,
    SemanticBatchReferenceV1,
    SemanticClaimV1,
    SemanticExecutionMode,
    SemanticMetadataV1,
    SemanticPolicyBindingV1,
    SemanticStepCommandV1,
    SemanticSubjectRefV1,
)

from ..model_assist import ModelAssist, model_catalog
from ..rule_engine import (
    CONFLICT,
    CORROBORATED,
    DETERMINISTIC,
    MODEL_ONLY,
    ArtifactDraft,
    GraphView,
    RuleEngine,
)
from .resolve_input import ResolveInput
from .seal_batch import SealBatch

_MODEL_TIERS = frozenset({CORROBORATED, MODEL_ONLY, CONFLICT})
_REVIEW_REASON = {
    "HEURISTIC": "HEURISTIC_RULE_REQUIRES_REVIEW",
    MODEL_ONLY: "MODEL_ONLY_REQUIRES_REVIEW",
    CONFLICT: "RULE_MODEL_CONFLICT_REQUIRES_REVIEW",
    CORROBORATED: "AGREEMENT_NOT_ACCEPTED_BY_POLICY",
}

_MODELS: dict[SemanticArtifactKind, Any] = {
    SemanticArtifactKind.SEMANTIC_METADATA: SemanticMetadataV1,
    SemanticArtifactKind.ENRICHMENT_VALUE: EnrichmentValueV1,
    SemanticArtifactKind.ENTITY_MENTION: EntityMentionV1,
    SemanticArtifactKind.SEMANTIC_CLAIM: SemanticClaimV1,
    SemanticArtifactKind.RELATIONSHIP_CLAIM: RelationshipClaimV1,
    SemanticArtifactKind.DERIVED_ASSESSMENT: DerivedAssessmentV1,
}
_PAGE = 500


@dataclass(frozen=True, slots=True)
class SemanticStepResult:
    batch: SemanticBatchReferenceV1
    summary: dict[str, Any]
    created: bool


def semantic_batch_uuid(effect_key: str) -> UUID:
    return UUID(hex=digest("semantic-batch-id", effect_key)[:32])


def _json(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {key: _json(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json(item) for item in value]
    return value


def artifact_exact_ref(organization_id: str, head: dict[str, Any]) -> ExactRefV1:
    return ExactRefV1(
        owner="L2-M06",
        kind="SEMANTIC_ARTIFACT",
        organization_id=organization_id,
        object_id=str(head["artifact_id"]),
        version=int(head["version"]),
        schema_name="data-platform.l2.m06.semantic-artifact",
        schema_version="1.0",
        checksum=str(head["checksum"]),
    )


def _object_id(extra: dict[str, Any] | None) -> str | None:
    """The other endpoint of a relationship claim / linked mention, when present."""
    if not extra:
        return None
    for key in ("object_subject", "linked_entity"):
        found = extra.get(key)
        reference = found.get("reference", found) if isinstance(found, dict) else found
        if isinstance(reference, dict) and reference.get("object_id"):
            return str(reference["object_id"])
        if reference is not None and getattr(reference, "object_id", None):
            return str(reference.object_id)
    return None


class ExecuteSemanticStep:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        normalization: NormalizationReaderPort,
        entities: EntityReaderPort,
        registry: Any,
        *,
        clock: Callable[[], datetime] | None = None,
        heartbeat: Callable[[], None] | None = None,
        payload_key_ref: str = "l2-m06-payload-store-v1",
        assist: ModelAssist | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._normalization = normalization
        self._entities = entities
        self._registry = registry
        self._resolve = ResolveInput(normalization, entities, registry)
        self._clock = clock or (lambda: datetime.now(UTC))
        self._heartbeat = heartbeat or (lambda: None)
        self._payload_key_ref = payload_key_ref
        self._assist = assist

    @property
    def model_assist(self) -> ModelAssist | None:
        return self._assist

    # -- persistence helpers ------------------------------------------------
    def _existing(self, organization_id: str, effect_key: str) -> SemanticStepResult | None:
        with self._uow_factory() as uow:
            effect = uow.store.get("effects", organization_id, effect_key)
            if not isinstance(effect, dict) or "batch_id" not in effect:
                return None
            batch = uow.store.get("batches", organization_id, str(effect["batch_id"]))
        if batch is None:
            return None
        reference = (
            batch
            if isinstance(batch, SemanticBatchReferenceV1)
            else SemanticBatchReferenceV1.model_validate(batch)
        )
        return SemanticStepResult(reference, dict(effect.get("summary", {})), False)

    def __call__(
        self, command: SemanticStepCommandV1, *, heartbeat: Callable[[], None] | None = None
    ) -> SemanticStepResult:
        if heartbeat is not None:
            previous = self._heartbeat
            self._heartbeat = heartbeat
            try:
                return self._execute(command)
            finally:
                self._heartbeat = previous
        return self._execute(command)

    def _execute(self, command: SemanticStepCommandV1) -> SemanticStepResult:
        bundle = command.input_bundle
        organization_id = bundle.organization_id
        existing = self._existing(organization_id, command.effect_key)
        if existing is not None:
            return existing
        model_mode = command.mode != SemanticExecutionMode.RULE_ONLY
        if model_mode and self._assist is None:
            # Model-backed modes need a pinned, reachable provider profile.
            raise SemanticDomainError(SemanticErrorCode.BLOCKED_CONFIGURATION)
        resolved = self._resolve(bundle, command.mode)
        policy_document = self._registry.document(
            "policy", organization_id, resolved.policy.checksum
        )
        schema_document = self._registry.document(
            "schema", organization_id, resolved.schema.checksum
        )
        engine = RuleEngine(policy_document, schema_document)
        binding = SemanticPolicyBindingV1(
            policy_root=resolved.policy.checksum,
            context_root=resolved.context.checksum,
            schema_root=resolved.schema.checksum,
            profile_digest=None,
        )
        assist = self._assist if model_mode else None
        model_binding = binding
        if assist is not None:
            assist.begin_step(model_catalog(policy_document), self._heartbeat)
            model_binding = binding.model_copy(update={"profile_digest": assist.profile_digest})
        policy_ref = ExactRefV1(
            owner="L2-M06",
            kind="POLICY_BUNDLE",
            organization_id=organization_id,
            object_id=resolved.policy.object_id[:128],
            version=resolved.policy.version,
            schema_name="data-platform.l2.m06.policy-bundle",
            schema_version="1.0",
            checksum=resolved.policy.checksum,
        )

        outputs: list[NormalizedRecordV1 | NormalizedArtifactV1] = []
        normalization = resolved.normalization
        cursor: str | None = None
        while True:
            page = self._normalization.read_page(
                NormalizationBatchReadRequestV2(
                    organization_id=organization_id,
                    consumer_module="L2-M06",
                    batch_id=normalization.batch_id,
                    batch_version=normalization.batch_version,
                    root_checksum=normalization.root_checksum,
                    cursor=cursor,
                    page_size=500,
                )
            )
            outputs.extend(
                item
                for item in page.outputs
                if isinstance(item, (NormalizedRecordV1, NormalizedArtifactV1))
            )
            self._heartbeat()
            cursor = page.next_cursor
            if cursor is None:
                break

        graph = GraphView()
        if resolved.entity_resolution is not None:
            reference = resolved.entity_resolution
            cursor = None
            while True:
                entity_page = self._entities.read_page(
                    EntityResolutionBatchReadRequestV2(
                        organization_id=organization_id,
                        consumer_module="L2-M06",
                        batch_id=reference.batch_id,
                        batch_version=reference.batch_version,
                        root_checksum=reference.root_checksum,
                        cursor=cursor,
                        page_size=500,
                    )
                )
                graph.add_page(entity_page)
                cursor = entity_page.next_cursor
                if cursor is None:
                    break
        self._heartbeat()

        drafts = engine.run(organization_id, outputs, graph, policy_ref, assist=assist)
        created_at = self._clock()
        refs, artifacts, heads, payloads = self._finalize(
            organization_id, drafts, engine, binding, created_at, model_binding
        )
        for _, head in heads:
            # The M04 batch (one per source asset) this step read: lets readers
            # place a document-level artifact on its file without the body.
            head["source_batch_id"] = str(normalization.batch_id)
        self._heartbeat()

        batch_uuid = semantic_batch_uuid(command.effect_key)
        batch_id = str(batch_uuid)
        ordered = sorted(refs, key=lambda item: (item.artifact_kind.value, item.logical_id))
        accepted = [item for item in ordered if item.disposition == "ACCEPTED"]
        pages_all = self._pages(organization_id, batch_id, "ALL", ordered)
        pages_accepted = self._pages(organization_id, batch_id, "ACCEPTED_ONLY", accepted)
        batch = SealBatch()(
            organization_id=organization_id,
            batch_id=batch_id,
            run_id=bundle.run_id,
            step_id=bundle.step_id,
            generation=bundle.generation,
            input_root=bundle.input_root,
            context_root=binding.context_root,
            policy_root=binding.policy_root,
            schema_root=binding.schema_root,
            profile_digest=model_binding.profile_digest,
            pages=tuple(tuple(page.items) for page in pages_all),
            sealed_at=created_at,
        )
        summary = {
            "mode": command.mode.value,
            "normalized_outputs": len(outputs),
            "graph_snapshots": len(graph.snapshots),
            "graph_relations": len(graph.relations),
            "artifacts": len(ordered),
            "new_artifact_versions": len(artifacts),
            "by_kind": dict(Counter(item.artifact_kind.value for item in ordered)),
            "by_disposition": dict(Counter(item.disposition for item in ordered)),
            "by_kind_disposition": dict(
                Counter(f"{item.artifact_kind.value}:{item.disposition}" for item in ordered)
            ),
            "by_tier": dict(Counter(draft.tier for draft in drafts)),
            "model": (
                None if assist is None else {"model": assist.model_name, **assist.stats.as_dict()}
            ),
        }
        chunks = [artifacts[start : start + 2_000] for start in range(0, len(artifacts), 2_000)]
        with self._uow_factory() as uow:
            uow.store.append_many("payloads", organization_id, payloads)
            uow.commit()
        for chunk in chunks:
            with self._uow_factory() as uow:
                uow.store.append_many("artifacts", organization_id, chunk)
                uow.commit()
            self._heartbeat()
        with self._uow_factory() as uow:
            uow.store.upsert_many("artifact_heads", organization_id, heads)
            uow.store.append_many(
                "batch_pages",
                organization_id,
                tuple(
                    (f"{batch_id}:1:{page.view}:{page.page_number}", page)
                    for page in (*pages_all, *pages_accepted)
                ),
            )
            uow.store.append("batches", organization_id, batch_id, batch)
            uow.store.append(
                "effects",
                organization_id,
                command.effect_key,
                {
                    "batch_id": batch_id,
                    "collection_root": batch.collection_root,
                    "summary": summary,
                    "run_id": str(bundle.run_id),
                    "step_id": str(bundle.step_id),
                },
            )
            uow.commit()
        return SemanticStepResult(batch, summary, True)

    # -- artifacts ----------------------------------------------------------
    def _confidence(self, engine: RuleEngine, tier: str) -> tuple[ConfidenceBreakdownV1, int]:
        if tier in _MODEL_TIERS:
            weights = engine._policy.get("model_scores", {}).get(tier, {})
            processor = int(weights.get("processor_bp", 8_000))
            evidence = int(weights.get("evidence_bp", 10_000))
            source = int(weights.get("source_bp", 9_000))
            consistency = int(weights.get("consistency_bp", 8_000))
            raw = (40 * processor + 30 * evidence + 15 * source + 15 * consistency) // 100
            agreed = tier == CORROBORATED and bool(
                engine._policy.get("model_assist", {}).get("accept_on_rule_model_agreement")
            )
            # Agreement of two independent processors on verbatim evidence is the
            # policy's calibration rule; anything else stays capped below acceptance.
            decision = raw if agreed else min(raw, 8_999)
            return (
                ConfidenceBreakdownV1(
                    processor_bp=processor,
                    evidence_bp=evidence,
                    source_bp=source,
                    consistency_bp=consistency,
                    raw_score_bp=raw,
                    decision_score_bp=decision,
                    calibration_state="CALIBRATED" if agreed else "UNCALIBRATED",
                ),
                decision,
            )
        if tier == DETERMINISTIC:
            return (
                ConfidenceBreakdownV1(
                    processor_bp=10_000,
                    evidence_bp=10_000,
                    source_bp=10_000,
                    consistency_bp=10_000,
                    raw_score_bp=10_000,
                    decision_score_bp=10_000,
                    calibration_state="CALIBRATED",
                ),
                10_000,
            )
        weights = engine._policy.get("heuristic_score", {})
        processor = int(weights.get("processor_bp", 8_500))
        evidence = int(weights.get("evidence_bp", 10_000))
        source = int(weights.get("source_bp", 9_000))
        consistency = int(weights.get("consistency_bp", 9_000))
        raw = (40 * processor + 30 * evidence + 15 * source + 15 * consistency) // 100
        decision = min(raw, 8_999)
        return (
            ConfidenceBreakdownV1(
                processor_bp=processor,
                evidence_bp=evidence,
                source_bp=source,
                consistency_bp=consistency,
                raw_score_bp=raw,
                decision_score_bp=decision,
                calibration_state="UNCALIBRATED",
            ),
            decision,
        )

    def _finalize(
        self,
        organization_id: str,
        drafts: list[ArtifactDraft],
        engine: RuleEngine,
        binding: SemanticPolicyBindingV1,
        created_at: datetime,
        model_binding: SemanticPolicyBindingV1 | None = None,
    ) -> tuple[
        list[ExactSemanticArtifactRefV1],
        list[tuple[str, SemanticArtifactReadResponseV1]],
        list[tuple[str, dict[str, Any]]],
        list[tuple[str, dict[str, Any]]],
    ]:
        unique: dict[str, ArtifactDraft] = {}
        for draft in drafts:
            unique.setdefault(draft.logical_id, draft)
        logical_ids = tuple(unique)
        current: dict[str, Any] = {}
        with self._uow_factory() as uow:
            for start in range(0, len(logical_ids), 5_000):
                current.update(
                    uow.store.get_many(
                        "artifact_heads", organization_id, logical_ids[start : start + 5_000]
                    )
                )
        refs: list[ExactSemanticArtifactRefV1] = []
        artifacts: list[tuple[str, SemanticArtifactReadResponseV1]] = []
        heads: list[tuple[str, dict[str, Any]]] = []
        payloads: dict[str, dict[str, Any]] = {}
        final_refs: dict[str, ExactRefV1] = {}
        for draft in unique.values():
            reasons: list[str] = []
            if not engine.key_allowed(draft.semantic_key):
                reasons.append("UNSUPPORTED_SEMANTIC_SCHEMA")
            if not engine.taxonomy_allowed(draft.taxonomy_code):
                reasons.append("INVALID_TAXONOMY")
            evidence = draft.evidence[:32]
            if not evidence:
                reasons.append("INVALID_EVIDENCE")
            confidence, score = self._confidence(engine, draft.tier)
            state: Literal["ACCEPTED", "REVIEW_REQUIRED", "REJECTED"]
            if reasons:
                state = "REJECTED"
            elif draft.tier == DETERMINISTIC or (
                draft.tier == CORROBORATED and confidence.calibration_state == "CALIBRATED"
            ):
                state = "ACCEPTED"
            else:
                state = "REVIEW_REQUIRED"
                reasons.append(_REVIEW_REASON.get(draft.tier, "HEURISTIC_RULE_REQUIRES_REVIEW"))
            draft_binding = (
                model_binding
                if model_binding is not None and draft.tier in _MODEL_TIERS
                else binding
            )
            disposition = ReviewDispositionV1(
                state=state,
                reason_codes=tuple(dict.fromkeys([*reasons, draft.rule_id])),
                machine_score_bp=score,
            )
            extra = dict(draft.extra)
            if draft.kind == SemanticArtifactKind.DERIVED_ASSESSMENT:
                facts = tuple(
                    final_refs[item] for item in draft.fact_logical_ids if item in final_refs
                )
                if not facts:
                    continue
                extra["fact_refs"] = facts
            payload: ProtectedPayloadRefV1 | None = None
            valid_value = extra.get("value_state") in (None, "VALID")
            if draft.payload_value is not None and valid_value:
                payload_checksum = digest("payload", draft.payload_value)
                payload = ProtectedPayloadRefV1(
                    payload_ref=f"m06-payload:{payload_checksum}",
                    payload_checksum=payload_checksum,
                    encryption_key_ref=self._payload_key_ref,
                )
                payloads[payload_checksum] = {"value": draft.payload_value}
            evidence_bindings = tuple(
                EvidenceBindingV1(evidence=ref, support_role=cast(Any, role))
                for ref, role in evidence
            )
            evidence_root = digest(
                "evidence-root", [item.evidence.checksum for item in evidence_bindings]
            )
            subject = SemanticSubjectRefV1(**draft.subject)
            content = digest(
                "artifact-content",
                {
                    "kind": draft.kind.value,
                    "semantic_key": draft.semantic_key,
                    "subject": _json(subject),
                    "evidence": _json(evidence_bindings),
                    "confidence": _json(confidence),
                    "disposition": _json(disposition),
                    "binding": _json(draft_binding),
                    "payload": None if payload is None else payload.payload_checksum,
                    "extra": _json(extra),
                },
            )
            head = current.get(draft.logical_id)
            if isinstance(head, dict) and head.get("content") == content:
                final_refs[draft.logical_id] = artifact_exact_ref(organization_id, head)
                refs.append(ExactSemanticArtifactRefV1.model_validate(head["reference"]))
                continue
            version = 1 if not isinstance(head, dict) else int(head["version"]) + 1
            predecessor = (
                None if not isinstance(head, dict) else artifact_exact_ref(organization_id, head)
            )
            artifact_id = digest("artifact-id", [draft.logical_id, version, content])
            checksum = digest(
                "artifact",
                [
                    artifact_id,
                    draft.logical_id,
                    version,
                    content,
                    None if predecessor is None else predecessor.checksum,
                ],
            )
            model = _MODELS[draft.kind].model_validate(
                {
                    "organization_id": organization_id,
                    "artifact_id": artifact_id,
                    "logical_id": draft.logical_id,
                    "version": version,
                    "predecessor": predecessor,
                    "artifact_kind": draft.kind,
                    "subject": subject,
                    "semantic_key": draft.semantic_key,
                    "payload": payload,
                    "evidence": evidence_bindings,
                    "evidence_root": evidence_root,
                    "support_coverage_bp": 10_000 if evidence_bindings else 0,
                    "confidence": confidence,
                    "disposition": disposition,
                    "binding": draft_binding,
                    "artifact_checksum": checksum,
                    "created_at": created_at,
                    **extra,
                }
            )
            reference = ExactSemanticArtifactRefV1(
                organization_id=organization_id,
                artifact_id=artifact_id,
                logical_id=draft.logical_id,
                version=version,
                artifact_kind=draft.kind,
                checksum=checksum,
                disposition=state,
                acceptance_basis="MACHINE" if state == "ACCEPTED" else None,
            )
            refs.append(reference)
            artifacts.append(
                (artifact_id, SemanticArtifactReadResponseV1(reference=reference, artifact=model))
            )
            head_value = {
                "artifact_id": artifact_id,
                "logical_id": draft.logical_id,
                "version": version,
                "checksum": checksum,
                "content": content,
                "kind": draft.kind.value,
                "semantic_key": draft.semantic_key,
                "tier": draft.tier,
                "disposition": state,
                "reference": reference.model_dump(mode="json"),
                # Index columns for "everything about X" reads (profiles).
                "subject_id": subject.reference.object_id,
                "object_id": _object_id(draft.extra),
            }
            heads.append((draft.logical_id, head_value))
            final_refs[draft.logical_id] = artifact_exact_ref(organization_id, head_value)
        return refs, artifacts, heads, list(payloads.items())

    def _pages(
        self,
        organization_id: str,
        batch_id: str,
        view: str,
        items: list[ExactSemanticArtifactRefV1],
    ) -> list[SemanticBatchPageV1]:
        chunks = [items[start : start + _PAGE] for start in range(0, len(items), _PAGE)] or [[]]
        pages: list[SemanticBatchPageV1] = []
        for index, chunk in enumerate(chunks, start=1):
            pages.append(
                SemanticBatchPageV1(
                    organization_id=organization_id,
                    batch_id=batch_id,
                    batch_version=1,
                    page_number=index,
                    view=view,  # type: ignore[arg-type]
                    items=tuple(chunk),
                    next_page_number=index + 1 if index < len(chunks) else None,
                    page_root=collection_root(
                        "semantic-page", tuple(item.checksum for item in chunk)
                    ),
                )
            )
        return pages


__all__ = [
    "ExecuteSemanticStep",
    "SemanticStepResult",
    "artifact_exact_ref",
    "semantic_batch_uuid",
]
