"""Update logical source metadata and owners with optimistic concurrency."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    require_write,
)
from data_platform.layer1_integration.m01_source_registry.application.commands._support import (
    append_mutation_effects,
    project_source,
    projection_body,
)
from data_platform.layer1_integration.m01_source_registry.application.idempotency import (
    find_replay,
    make_receipt,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    CommandMetadata,
    CommandResult,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    OwnerDirectory,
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
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OwnerId,
)


@dataclass(frozen=True, slots=True)
class UpdateSourceInput:
    source_id: UUID
    display_name: DisplayName | None = None
    technical_owner_id: OwnerId | None = None
    business_owner_id: OwnerId | None = None
    change_business_owner: bool = False


class UpdateSource:
    def __init__(
        self, uow_factory: UnitOfWorkFactory, owners: OwnerDirectory, uuid7: Uuid7Generator
    ) -> None:
        self._uow_factory = uow_factory
        self._owners = owners
        self._uuid7 = uuid7

    def execute(self, command: UpdateSourceInput, metadata: CommandMetadata) -> CommandResult:
        require_write(metadata.context)
        for owner in (command.technical_owner_id, command.business_owner_id):
            if owner is None:
                continue
            fact = self._owners.get_owner(owner.value)
            if (
                fact is None
                or not fact.active
                or fact.organization_id != metadata.context.organization_id
            ):
                raise SourceRegistryError("L1-FORBIDDEN", "owner is not available", status=403)
        request_hash = canonical_hash(command)
        with self._uow_factory() as uow:
            replay = find_replay(
                uow.receipts,
                metadata=metadata,
                command_kind="UPDATE_SOURCE",
                request_hash=request_hash,
            )
            if replay is not None:
                return replay
            source = uow.sources.get(
                metadata.context.organization_id, command.source_id, for_update=True
            )
            if source is None:
                raise SourceRegistryError("L1-SOURCE-NOT-FOUND", "source was not found", status=404)
            source.require_etag(metadata.if_match or "")
            before_hash = canonical_hash(project_source(source, metadata.context))
            source.update_metadata(
                display_name=command.display_name,
                technical_owner_id=command.technical_owner_id,
                business_owner_id=command.business_owner_id,
                change_business_owner=command.change_business_owner,
                occurred_at=metadata.occurred_at,
            )
            body = projection_body(project_source(source, metadata.context))
            result = CommandResult(200, body, source.etag)
            uow.sources.save(source)
            append_mutation_effects(
                uow,
                source=source,
                context=metadata.context,
                occurred_at=metadata.occurred_at,
                action="UPDATE_SOURCE",
                event_type="SOURCE_METADATA_UPDATED",
                before_hash=before_hash,
                after_hash=canonical_hash(body),
                reason=None,
                payload=body,
                uuid7=self._uuid7,
            )
            uow.receipts.add(
                make_receipt(
                    metadata=metadata,
                    command_kind="UPDATE_SOURCE",
                    request_hash=request_hash,
                    result=result,
                )
            )
            uow.commit()
            return result
