"""Idempotently consume a semantic step command."""

from typing import cast

from data_platform.layer2_processing.m06_semantic_enrichment.domain.identifiers import (
    SessionIdentity,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.sessions import SemanticSession
from data_platform.layer2_processing.m06_semantic_enrichment.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import SemanticStepCommandV1

from ..models import WorkResult


class ConsumeSemanticStep:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow_factory = uow_factory

    def __call__(self, command: SemanticStepCommandV1) -> WorkResult:
        organization_id = command.input_bundle.organization_id
        with self._uow_factory() as uow:
            existing = uow.store.get("effects", organization_id, command.effect_key)
            if existing is not None:
                return cast(WorkResult, existing)
            identity = SessionIdentity(
                organization_id,
                str(command.input_bundle.run_id),
                str(command.input_bundle.step_id),
                command.input_bundle.generation,
            )
            session_id = str(command.command_id)
            session = SemanticSession(
                identity=identity,
                input_root=command.input_bundle.input_root,
                context_root=command.input_bundle.context_root or "0" * 64,
                policy_root=command.input_bundle.policy_root or "0" * 64,
                schema_root=next(
                    item.reference.checksum
                    for item in command.input_bundle.inputs
                    if item.role.value == "SCHEMA_ASSIGNMENT"
                ),
                profile_digest=next(
                    (
                        item.reference.checksum
                        for item in command.input_bundle.inputs
                        if item.role.value == "MODEL_PROFILE"
                    ),
                    None,
                ),
                fence_token=command.fencing_token,
            )
            result = WorkResult("CREATED", session_id)
            uow.store.append("sessions", organization_id, session_id, session)
            uow.store.append("effects", organization_id, command.effect_key, result)
            uow.commit()
            return result


__all__ = ["ConsumeSemanticStep"]
