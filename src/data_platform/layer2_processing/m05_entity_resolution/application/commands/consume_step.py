from typing import cast

from data_platform.layer2_processing.m05_entity_resolution.application.models import (
    ResolutionCommand,
    WorkResult,
)
from data_platform.layer2_processing.m05_entity_resolution.domain import ResolutionSession
from data_platform.layer2_processing.m05_entity_resolution.ports import UnitOfWorkFactory


class ConsumeResolutionStep:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self.uow_factory = uow_factory

    def __call__(self, command: ResolutionCommand) -> WorkResult:
        with self.uow_factory() as uow:
            existing = uow.store.get(
                "effects", command.organization_id, command.semantic_effect_key
            )
            if existing is not None:
                return cast(WorkResult, existing)
            session = ResolutionSession(
                command.command_id,
                command.organization_id,
                command.semantic_effect_key,
                command.input_root,
                "UNRESOLVED",
            )
            result = WorkResult("CREATED", session.session_id)
            uow.store.append("sessions", command.organization_id, session.session_id, session)
            uow.store.append(
                "effects", command.organization_id, command.semantic_effect_key, result
            )
            uow.commit()
            return result
