"""Accept and deduplicate M01 normalization commands."""

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    NormalizationError,
    NormalizationSession,
    SessionState,
    checksum,
)
from data_platform.layer2_processing.m04_cleaning_normalization.ports import (
    Clock,
    CommandReceipt,
    IdGenerator,
    UnitOfWorkFactory,
)

from ..authorization import require_execution
from ..models import IntakeResult


class ConsumeStep:
    def __init__(self, uow_factory: UnitOfWorkFactory, clock: Clock, ids: IdGenerator) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._ids = ids

    def __call__(self, command: ProcessingStepCommandV1) -> IntakeResult:
        now = self._clock.now()
        require_execution(
            target_module=command.target_module,
            operation=command.operation,
            lease_expires_at=command.lease_expires_at,
            deadline_at=command.context.deadline_at,
            now=now,
        )
        if len(command.input_artifacts) != 1:
            raise NormalizationError("L2-M04-INPUT-COUNT-INVALID")
        digest = checksum("L2-M04-COMMAND-V1", command.model_dump())
        with self._uow_factory() as uow:
            existing = uow.store.get_command(command.context.organization_id, command.command_id)
            if existing is not None:
                if existing.command_digest != digest:
                    raise NormalizationError("L2-M04-COMMAND-DIGEST-MISMATCH")
                updated = uow.store.record_redelivery(existing)
                uow.commit()
                return IntakeResult(updated.session_id, True, updated.delivery_count)
            by_effect = uow.store.get_session_by_effect(
                command.context.organization_id, command.semantic_effect_key
            )
            session_id = by_effect.session_id if by_effect is not None else self._ids.new()
            receipt = CommandReceipt(
                command.context.organization_id, command.command_id, digest, session_id
            )
            uow.store.add_command(receipt)
            if by_effect is None:
                uow.store.add_session(
                    NormalizationSession(
                        organization_id=command.context.organization_id,
                        session_id=session_id,
                        semantic_effect_key=command.semantic_effect_key,
                        state=SessionState.RECEIVED,
                        fencing_token=command.fencing_token,
                        revision=0,
                        deadline_at=command.context.deadline_at,
                    )
                )
            uow.commit()
            return IntakeResult(session_id, by_effect is not None, 1)


__all__ = ["ConsumeStep"]
