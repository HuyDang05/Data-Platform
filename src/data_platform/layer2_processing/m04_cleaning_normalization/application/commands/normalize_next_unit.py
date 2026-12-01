"""Stage one bounded canonical unit and advance its exact checkpoint."""

from dataclasses import replace
from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    checksum,
    record_checkpoint,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    NormalizationContentStore,
    UnitOfWorkFactory,
    UnitReceipt,
)

from ..models import UnitResult


class NormalizeNextUnit:
    def __init__(self, uow_factory: UnitOfWorkFactory, content: NormalizationContentStore) -> None:
        self._uow_factory = uow_factory
        self._content = content

    def __call__(
        self,
        *,
        organization_id: str,
        session_id: UUID,
        checkpoint_id: UUID,
        policy_binding_digest: str,
        input_checksum: str,
        position: int,
        canonical_payload: bytes,
        lineage_root: str,
        observation_root: str,
    ) -> UnitResult:
        staging_key, content_checksum, _ = self._content.stage(organization_id, canonical_payload)
        unit_id = checksum(
            "L2-M04-UNIT-RECEIPT-V1",
            {"session": str(session_id), "position": position, "content": content_checksum},
        )
        content_key = self._content.seal(organization_id, staging_key, content_checksum)
        with self._uow_factory() as uow:
            session = uow.store.get_session(organization_id, session_id)
            if session is None:
                raise ValueError("normalization session not found")
            checkpoint = record_checkpoint(
                organization_id=organization_id,
                checkpoint_id=checkpoint_id,
                input_checksum=input_checksum,
                policy_binding_digest=policy_binding_digest,
                revision=session.revision + 1,
                next_record_ordinal=position + 1,
                last_unit_receipt_id=unit_id,
                predecessor_checkpoint_id=session.checkpoint_id,
            )
            receipt = UnitReceipt(
                organization_id,
                session_id,
                unit_id,
                position,
                content_key,
                content_checksum,
                lineage_root,
                observation_root,
            )
            advanced = replace(session, checkpoint_id=checkpoint_id, revision=session.revision + 1)
            uow.store.commit_unit(receipt, checkpoint, advanced, expected_revision=session.revision)
            uow.commit()
        return UnitResult(session_id, unit_id, checkpoint_id, False)


__all__ = ["NormalizeNextUnit"]
