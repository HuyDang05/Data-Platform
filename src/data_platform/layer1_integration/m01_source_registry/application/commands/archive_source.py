"""Archive a source after one-time confirmation consumption."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    require_admin,
)
from data_platform.layer1_integration.m01_source_registry.application.commands._support import (
    append_mutation_effects,
    project_source,
    projection_body,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.create_archive_confirmation import (
    archive_token_digest,
)
from data_platform.layer1_integration.m01_source_registry.application.idempotency import (
    find_replay,
    make_receipt,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    CommandMetadata,
    CommandResult,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.persistence import (
    UnitOfWorkFactory,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.runtime import (
    Uuid7Generator,
)
from data_platform.layer1_integration.m01_source_registry.domain.canonicalization import (
    canonical_hash,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError


@dataclass(frozen=True, slots=True)
class ArchiveSourceInput:
    source_id: UUID
    confirmation_token: str


class ArchiveSource:
    def __init__(self, uow_factory: UnitOfWorkFactory, uuid7: Uuid7Generator) -> None:
        self._uow_factory = uow_factory
        self._uuid7 = uuid7

    def execute(self, command: ArchiveSourceInput, metadata: CommandMetadata) -> CommandResult:
        require_admin(metadata.context)
        request_hash = canonical_hash(command)
        with self._uow_factory() as uow:
            replay = find_replay(
                uow.receipts,
                metadata=metadata,
                command_kind="ARCHIVE_SOURCE",
                request_hash=request_hash,
            )
            if replay is not None:
                return replay
            source = uow.sources.get(
                metadata.context.organization_id, command.source_id, for_update=True
            )
            if source is None:
                raise SourceRegistryError("L1-SOURCE-NOT-FOUND", "source was not found", status=404)
            confirmation = uow.confirmations.consume(
                metadata.context.organization_id,
                command.source_id,
                archive_token_digest(command.confirmation_token),
                metadata.context.principal_id,
            )
            if confirmation is None or confirmation.expires_at <= metadata.occurred_at:
                raise SourceRegistryError(
                    "L1-ARCHIVE-CONFIRMATION-INVALID",
                    "archive confirmation is invalid or expired",
                    status=412,
                )
            before_hash = canonical_hash(project_source(source, metadata.context))
            source.archive(metadata.occurred_at)
            body = projection_body(project_source(source, metadata.context))
            result = CommandResult(200, body, source.etag)
            uow.sources.save(source)
            append_mutation_effects(
                uow,
                source=source,
                context=metadata.context,
                occurred_at=metadata.occurred_at,
                action="ARCHIVE_SOURCE",
                event_type="SOURCE_ARCHIVED",
                before_hash=before_hash,
                after_hash=canonical_hash(body),
                reason="confirmed archive",
                payload=body,
                uuid7=self._uuid7,
                config_version_id=source.published_config_version_id,
            )
            uow.receipts.add(
                make_receipt(
                    metadata=metadata,
                    command_kind="ARCHIVE_SOURCE",
                    request_hash=request_hash,
                    result=result,
                )
            )
            uow.commit()
            return result
