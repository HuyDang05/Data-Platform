"""M01 step executor adapter for L2-M05."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
    ProcessingStepStatusV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
    NormalizationBatchResolveRequestV1,
    NormalizedArtifactV1,
    NormalizedRecordV1,
)
from data_platform.layer2_processing.m05_entity_resolution.application.commands.consume_step import (
    ConsumeResolutionStep,
)
from data_platform.layer2_processing.m05_entity_resolution.application.commands.seal_batch import (
    SealBatch,
)
from data_platform.layer2_processing.m05_entity_resolution.application.models import (
    ResolutionCommand,
)
from data_platform.layer2_processing.m05_entity_resolution.application.runtime_engine import (
    ResolutionRuntimeEngine,
    ResolutionRuntimeResult,
)
from data_platform.layer2_processing.m05_entity_resolution.domain import digest as resolution_digest
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    InMemoryPolicyCatalog as InMemoryResolutionPolicyCatalog,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    LocalBlockingIndex,
    seed_development_resolution_catalog,
)
from data_platform.layer2_processing.m05_entity_resolution.infrastructure import (
    LocalContentStore as LocalResolutionContentStore,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    EntityResolutionBatchPageV1,
)

from .common import stable_uuid, success_status


class EntityResolutionExecutor:
    """Run the registered, persistent and evidence-bound M05 resolution engine."""

    def __init__(
        self,
        normalization: Any,
        runtime_or_uow: Any,
        heartbeat: Callable[[ProcessingStepCommandV1], None] | None = None,
    ) -> None:
        self.normalization = normalization
        # Large collections take longer than one execution lease; renew it per
        # page like M02/M04 so a healthy step is never recovered as lost.
        self.heartbeat = heartbeat
        if hasattr(runtime_or_uow, "engine") and hasattr(runtime_or_uow, "uow_factory"):
            self.runtime = runtime_or_uow
            self.uow_factory = runtime_or_uow.uow_factory
            self.engine = runtime_or_uow.engine
            self._development_catalog = None
        else:
            self.runtime = None
            self.uow_factory = runtime_or_uow
            catalog = InMemoryResolutionPolicyCatalog()
            self._development_catalog = catalog
            self.engine = ResolutionRuntimeEngine(
                policy_catalog=catalog,
                block_index=LocalBlockingIndex(),
                content_store=LocalResolutionContentStore(),
                uow_factory=runtime_or_uow,
            )
        self.consume = ConsumeResolutionStep(self.uow_factory)
        self.seal = SealBatch()

    def __call__(self, command: ProcessingStepCommandV1) -> ProcessingStepStatusV1:
        artifact = command.input_artifacts[0]
        if self._development_catalog is not None:
            seed_development_resolution_catalog(
                self._development_catalog, command.context.organization_id
            )
        result = self.consume(
            ResolutionCommand(
                organization_id=command.context.organization_id,
                command_id=str(command.command_id),
                input_artifact_id=str(artifact.artifact_id),
                input_root=artifact.checksum_sha256,
                semantic_effect_key=command.semantic_effect_key,
                fencing_token=command.fencing_token,
            )
        )
        reference = self.normalization.resolve_normalization_batch_reference(
            NormalizationBatchResolveRequestV1(
                organization_id=command.context.organization_id, artifact=artifact
            )
        )
        decisions: list[Any] = []
        snapshots: list[Any] = []
        relations: list[Any] = []
        transitions: list[Any] = []
        evaluations: dict[str, Any] = {}
        policy_checksums: set[str] = set()
        normalized_output_count = 0
        member_count = 0
        out_of_scope: dict[str, int] = {}
        purged_blocks: dict[str, int] = {}
        cursor: str | None = None
        while True:
            page = self.normalization.read_normalized_page(
                NormalizationBatchReadRequestV1(
                    organization_id=command.context.organization_id,
                    consumer_module="L2-M05",
                    batch_id=reference.batch_id,
                    root_checksum=reference.root_checksum,
                    cursor=cursor,
                    page_size=500,
                )
            )
            page_outputs = tuple(
                output
                for output in page.outputs
                if isinstance(output, (NormalizedRecordV1, NormalizedArtifactV1))
            )
            normalized_output_count += len(page_outputs)
            if page_outputs:
                page_result = self.engine.execute(page_outputs, reference.root_checksum)
                # The engine durably stores member/candidate/feature evidence.
                # Holding those potentially combinatorial collections for all
                # pages caused large Mongo batches to exhaust the solo worker.
                decisions.extend(page_result.decisions)
                snapshots.extend(page_result.snapshots)
                relations.extend(page_result.relations)
                transitions.extend(page_result.transitions)
                evaluations.update(
                    {item.evaluation_checksum: item for item in page_result.evaluations}
                )
                policy_checksums.update(page_result.policy_checksums)
                member_count += len(page_result.members)
                for reason, count in page_result.out_of_scope.items():
                    out_of_scope[reason] = out_of_scope.get(reason, 0) + count
                for code, count in page_result.purged_blocks.items():
                    purged_blocks[code] = purged_blocks.get(code, 0) + count
            if self.heartbeat is not None:
                self.heartbeat(command)
            cursor = page.next_cursor
            if cursor is None:
                break
        if normalized_output_count != reference.output_count:
            raise ValueError("L2-M05-UPSTREAM-COUNT-MISMATCH")
        runtime_result = ResolutionRuntimeResult(
            members=(),
            candidates=(),
            feature_vectors=(),
            decisions=tuple(decisions),
            review_requirements=(),
            snapshots=tuple(snapshots),
            relations=tuple(relations),
            transitions=tuple(transitions),
            evaluations=tuple(evaluations.values()),
            policy_checksums=tuple(sorted(policy_checksums)),
        )
        batch_id = stable_uuid("m05-batch", command.semantic_effect_key)
        checkpoint_id = stable_uuid("m05-checkpoint", command.semantic_effect_key)
        batch = self.seal(
            command.context.organization_id,
            batch_id,
            checkpoint_id,
            tuple(item.decision_checksum for item in runtime_result.decisions),
            tuple(item.snapshot_checksum for item in runtime_result.snapshots),
            tuple(item.relation_checksum for item in runtime_result.relations),
            tuple(item.transition_checksum for item in runtime_result.transitions),
            tuple(item.evaluation_checksum for item in runtime_result.evaluations),
        )
        with self.uow_factory() as uow:
            store = uow.store
            put_batch = getattr(store, "put_batch", None)
            put_page = getattr(store, "put_page", None)
            if not callable(put_batch) or not callable(put_page):
                raise ValueError("L2-M05-PERSISTENCE-NOT-AVAILABLE")
            put_batch(batch)
            page_size = 500
            total = max(
                len(runtime_result.decisions),
                len(runtime_result.snapshots),
                len(runtime_result.relations),
                len(runtime_result.transitions),
                len(runtime_result.evaluations),
                1,
            )
            for start in range(0, total, page_size):
                page_decisions = runtime_result.decisions[start : start + page_size]
                page_snapshots = runtime_result.snapshots[start : start + page_size]
                page_relations = runtime_result.relations[start : start + page_size]
                page_transitions = runtime_result.transitions[start : start + page_size]
                page_evaluations = runtime_result.evaluations[start : start + page_size]
                next_cursor = str(start + page_size) if start + page_size < total else None
                page_material = {
                    "batch": str(batch_id),
                    "root": batch.root_checksum,
                    "cursor": start,
                    "decisions": [item.decision_checksum for item in page_decisions],
                    "snapshots": [item.snapshot_checksum for item in page_snapshots],
                    "relations": [item.relation_checksum for item in page_relations],
                    "transitions": [item.transition_checksum for item in page_transitions],
                    "evaluations": [item.evaluation_checksum for item in page_evaluations],
                }
                output_page = EntityResolutionBatchPageV1(
                    organization_id=command.context.organization_id,
                    batch_id=batch_id,
                    root_checksum=batch.root_checksum,
                    decisions=page_decisions,
                    snapshots=page_snapshots,
                    relations=page_relations,
                    transitions=page_transitions,
                    evaluations=page_evaluations,
                    next_cursor=next_cursor,
                    page_checksum=resolution_digest("batch-page", page_material),
                )
                put_page(output_page, cursor=None if start == 0 else str(start))
            store.append(
                "effects",
                command.context.organization_id,
                f"{command.semantic_effect_key}:terminal",
                {
                    "state": "SEALED",
                    "batch_id": str(batch_id),
                    "root": batch.root_checksum,
                    "intake": result.reference_id,
                    "policy_checksums": runtime_result.policy_checksums,
                    # Safe counters for operators: why a step produced no
                    # entities (outside the entity model) and what was purged.
                    "normalized_outputs": normalized_output_count,
                    "members": member_count,
                    "out_of_scope": out_of_scope,
                    "purged_blocks": purged_blocks,
                },
            )
            uow.commit()
        return success_status(
            command,
            producer_module="L2-M05",
            checkpoint_id=checkpoint_id,
            checkpoint_checksum=resolution_digest(
                "terminal-checkpoint", [str(checkpoint_id), batch.root_checksum]
            ),
            artifact_id=batch_id,
            artifact_kind="ENTITY_RESOLUTION_BATCH",
            artifact_checksum=batch.root_checksum,
        )
