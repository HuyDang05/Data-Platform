"""Disable a source and durably request downstream reference revocation."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    require_admin,
)
from data_platform.layer1_integration.m01_source_registry.application.commands._support import (
    append_mutation_effects,
    project_source,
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
class DisableSourceInput:
    source_id: UUID
    reason: str


class DisableSource:
    def __init__(self, uow_factory: UnitOfWorkFactory, uuid7: Uuid7Generator) -> None:
        self._uow_factory = uow_factory
        self._uuid7 = uuid7

    def execute(self, command: DisableSourceInput, metadata: CommandMetadata) -> CommandResult:
        require_admin(metadata.context)
        request_hash = canonical_hash(command)
        with self._uow_factory() as uow:
            replay = find_replay(
                uow.receipts,
                metadata=metadata,
                command_kind="DISABLE_SOURCE",
                request_hash=request_hash,
            )
            if replay is not None:
                return replay
            source = uow.sources.get(
                metadata.context.organization_id, command.source_id, for_update=True
            )
            if source is None:
                raise SourceRegistryError("L1-SOURCE-NOT-FOUND", "source was not found", status=404)
            before_hash = canonical_hash(project_source(source, metadata.context))
            reason = source.disable(command.reason, metadata.occurred_at)
            intent_id = self._uuid7()
            body = {
                "source_id": str(source.source_id.value),
                "lifecycle": "DISABLED",
                "revoke_status": "PENDING",
                "correlation_id": str(metadata.context.correlation_id),
                "intent_id": str(intent_id),
            }
            result = CommandResult(202, body, source.etag)
            uow.sources.save(source)
            append_mutation_effects(
                uow,
                source=source,
                context=metadata.context,
                occurred_at=metadata.occurred_at,
                action="DISABLE_SOURCE",
                event_type="REFERENCE_REVOKE_REQUESTED",
                before_hash=before_hash,
                after_hash=canonical_hash(body),
                reason=reason,
                payload={
                    "schema_version": "1.0",
                    "intent_id": str(intent_id),
                    "source_id": str(source.source_id.value),
                    "organization_id": source.organization_id.value,
                    "config_version_id": (
                        str(source.published_config_version_id)
                        if source.published_config_version_id
                        else None
                    ),
                    "reason_code": "SOURCE_DISABLED",
                    "requested_by": metadata.context.principal_id,
                    "request_id": str(metadata.context.request_id),
                    "correlation_id": str(metadata.context.correlation_id),
                    "occurred_at": metadata.occurred_at.isoformat(),
                },
                uuid7=self._uuid7,
                config_version_id=source.published_config_version_id,
            )
            uow.receipts.add(
                make_receipt(
                    metadata=metadata,
                    command_kind="DISABLE_SOURCE",
                    request_hash=request_hash,
                    result=result,
                )
            )
            uow.commit()
            return result
