from uuid import UUID

from data_platform.layer2_processing.m05_entity_resolution.domain import digest
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    EntityResolutionBatchReferenceV1,
)


class SealBatch:
    def __call__(
        self,
        organization_id: str,
        batch_id: UUID,
        checkpoint_id: UUID,
        decision_roots: tuple[str, ...],
        snapshot_roots: tuple[str, ...],
        relation_roots: tuple[str, ...],
        transition_roots: tuple[str, ...] = (),
        evaluation_roots: tuple[str, ...] = (),
    ) -> EntityResolutionBatchReferenceV1:
        root = digest(
            "resolution-batch",
            [
                decision_roots,
                snapshot_roots,
                relation_roots,
                transition_roots,
                evaluation_roots,
            ],
        )
        return EntityResolutionBatchReferenceV1(
            organization_id=organization_id,
            batch_id=batch_id,
            decision_count=len(decision_roots),
            entity_snapshot_count=len(snapshot_roots),
            relation_count=len(relation_roots),
            transition_count=len(transition_roots),
            evaluation_count=len(evaluation_roots),
            root_checksum=root,
            terminal_checkpoint_id=checkpoint_id,
        )
