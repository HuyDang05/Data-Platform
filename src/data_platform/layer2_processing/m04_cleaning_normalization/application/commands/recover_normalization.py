"""Resume only from the last durable normalization checkpoint."""

from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.domain import SessionState
from data_platform.layer2_processing.m04_cleaning_normalization.ports import UnitOfWorkFactory


class RecoverNormalization:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, organization_id: str, session_id: UUID) -> tuple[UUID | None, int]:
        with self._uow_factory() as uow:
            session = uow.store.get_session(organization_id, session_id)
            if session is None:
                raise ValueError("normalization session not found")
            if session.state in {SessionState.FAILED, SessionState.QUARANTINED}:
                raise ValueError("terminal failed session cannot resume")
            return session.checkpoint_id, session.revision


__all__ = ["RecoverNormalization"]
