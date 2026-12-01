"""Consume and deduplicate M01 extraction commands transactionally."""

from __future__ import annotations

import hashlib

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m03_document_extraction.application.models import CommandResult
from data_platform.layer2_processing.m03_document_extraction.domain import (
    ExtractionSession,
    canonical_json,
)
from data_platform.layer2_processing.m03_document_extraction.ports import (
    Clock,
    CommandReceipt,
    IdGenerator,
    UnitOfWorkFactory,
)


class ConsumeStep:
    def __init__(self, uow: UnitOfWorkFactory, clock: Clock, ids: IdGenerator) -> None:
        self._uow = uow
        self._clock = clock
        self._ids = ids

    def __call__(self, command: ProcessingStepCommandV1) -> CommandResult:
        if command.target_module != "L2-M03" or command.operation != "EXTRACT_DOCUMENT":
            raise ValueError("command is not routed to L2-M03")
        if command.source_handoff is None:
            raise ValueError("M03 command requires exact source handoff")
        organization_id = command.context.organization_id
        digest = hashlib.sha256(canonical_json(command.model_dump(mode="json"))).hexdigest()
        with self._uow() as uow:
            prior = uow.store.get_command(organization_id, command.command_id)
            if prior is not None:
                if prior.command_digest != digest:
                    raise ValueError("same command identity has different digest")
                updated = uow.store.record_redelivery(prior)
                session = uow.store.get_session(organization_id, updated.session_id)
                if session is None:
                    raise RuntimeError("command receipt references missing session")
                uow.commit()
                return CommandResult(session=session, duplicate=True)
            session = uow.store.get_session_by_effect(organization_id, command.semantic_effect_key)
            if session is None:
                session = ExtractionSession(
                    session_id=self._ids.new(),
                    organization_id=organization_id,
                    semantic_effect_key=command.semantic_effect_key,
                    state="ACCEPTED",
                    revision=1,
                    fencing_token=command.fencing_token,
                    attempt=command.attempt,
                    max_attempts=command.max_attempts,
                    deadline_at=command.context.deadline_at,
                    checkpoint_reference_id=(
                        command.checkpoint.checkpoint_reference_id
                        if command.checkpoint is not None
                        else None
                    ),
                )
                uow.store.add_session(session)
            uow.store.add_command(
                CommandReceipt(
                    organization_id=organization_id,
                    command_id=command.command_id,
                    command_digest=digest,
                    semantic_effect_key=command.semantic_effect_key,
                    session_id=session.session_id,
                    delivery_count=1,
                    accepted_at=self._clock.now(),
                )
            )
            uow.commit()
            return CommandResult(session=session, duplicate=False)


__all__ = ["ConsumeStep"]
