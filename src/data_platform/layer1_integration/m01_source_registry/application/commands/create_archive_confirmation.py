"""Issue a short-lived one-time archive confirmation."""

from __future__ import annotations

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    require_admin,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    ArchiveConfirmationRecord,
    CommandMetadata,
    CommandResult,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.runtime import (
    Uuid7Generator,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError


@dataclass(frozen=True, slots=True)
class CreateArchiveConfirmationInput:
    source_id: UUID


def archive_token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class CreateArchiveConfirmation:
    def __init__(self, uow_factory: UnitOfWorkFactory, uuid7: Uuid7Generator) -> None:
        self._uow_factory = uow_factory
        self._uuid7 = uuid7

    def execute(
        self, command: CreateArchiveConfirmationInput, metadata: CommandMetadata
    ) -> CommandResult:
        require_admin(metadata.context)
        with self._uow_factory() as uow:
            source = uow.sources.get(metadata.context.organization_id, command.source_id)
            if source is None:
                raise SourceRegistryError("L1-SOURCE-NOT-FOUND", "source was not found", status=404)
            token = secrets.token_urlsafe(32)
            confirmation_id = self._uuid7()
            expires_at = metadata.occurred_at + timedelta(minutes=15)
            uow.confirmations.add(
                ArchiveConfirmationRecord(
                    confirmation_id,
                    metadata.context.organization_id,
                    command.source_id,
                    archive_token_digest(token),
                    expires_at,
                    metadata.context.principal_id,
                )
            )
            uow.commit()
            return CommandResult(
                201,
                {
                    "confirmation_id": str(confirmation_id),
                    "confirmation_token": token,
                    "expires_at": expires_at.isoformat(),
                },
            )
