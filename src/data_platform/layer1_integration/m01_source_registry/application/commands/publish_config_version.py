"""Publish an eligible configuration version or reactivate a disabled source."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    require_write,
)
from data_platform.layer1_integration.m01_source_registry.application.commands._connector_policy import (
    require_connector_action,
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
    AdapterDescriptorReader,
    PublishFactReader,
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
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    ConfigLifecycle,
    SourceLifecycle,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.policies import (
    PublishFacts,
    failed_publish_gates,
)


@dataclass(frozen=True, slots=True)
class PublishConfigVersionInput:
    source_id: UUID
    version_no: int


class PublishConfigVersion:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        adapters: AdapterDescriptorReader,
        facts: PublishFactReader,
        uuid7: Uuid7Generator,
    ) -> None:
        self._uow_factory = uow_factory
        self._adapters = adapters
        self._facts = facts
        self._uuid7 = uuid7

    def execute(
        self, command: PublishConfigVersionInput, metadata: CommandMetadata
    ) -> CommandResult:
        require_write(metadata.context)
        request_hash = canonical_hash(command)
        with self._uow_factory() as read_uow:
            source_snapshot = read_uow.sources.get(
                metadata.context.organization_id, command.source_id
            )
        if source_snapshot is None:
            raise SourceRegistryError("L1-SOURCE-NOT-FOUND", "source was not found", status=404)
        require_connector_action(self._adapters, source_snapshot.source_type, "PUBLISH")
        target_snapshot = source_snapshot.versions.get(command.version_no)
        if target_snapshot is None:
            raise SourceRegistryError(
                "L1-CONFIG-NOT-FOUND", "config version was not found", status=404
            )
        target_pin = target_snapshot.configuration.adapter_pin
        descriptor = (
            self._adapters.get_exact(source_snapshot.source_type, target_pin)
            if target_pin is not None
            else None
        )
        fact = self._facts.get_publish_fact(
            source_snapshot.source_id.value, target_snapshot.config_version_id
        )
        failures: list[str] = []
        if target_pin is None or descriptor is None:
            failures.append("ADAPTER_DESCRIPTOR_REQUIRED")
        elif (
            descriptor.key != target_pin.key
            or descriptor.version != target_pin.version
            or descriptor.checksum != target_pin.checksum
        ):
            failures.append("ADAPTER_PIN_MISMATCH")
        if fact is None:
            failures.append("PUBLISH_FACT_REQUIRED")
        if descriptor is not None and fact is not None:
            failures.extend(
                failed_publish_gates(
                    PublishFacts(
                        validation_succeeded=fact.validation_succeeded,
                        discovery_succeeded=fact.discovery_succeeded,
                        adapter_enabled=descriptor.enabled,
                        fact_config_version_id=str(fact.config_version_id),
                        target_config_version_id=str(target_snapshot.config_version_id),
                        candidate_observed_at=fact.candidate_observed_at,
                        now=metadata.occurred_at,
                    )
                )
            )
        if source_snapshot.business_owner_id is None:
            failures.append("BUSINESS_OWNER_REQUIRED")
        if failures:
            raise SourceRegistryError(
                "L1-PUBLISH-PRECONDITION-FAILED",
                "publication preconditions failed",
                failed_gates=tuple(dict.fromkeys(failures)),
            )
        if fact is None:
            raise SourceRegistryError(
                "L1-PUBLISH-PRECONDITION-FAILED",
                "publication fact is required",
                failed_gates=("PUBLISH_FACT_REQUIRED",),
            )
        with self._uow_factory() as uow:
            replay = find_replay(
                uow.receipts,
                metadata=metadata,
                command_kind="PUBLISH_CONFIG_VERSION",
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
            target = source.versions.get(command.version_no)
            if target is None or target.config_version_id != fact.config_version_id:
                raise SourceRegistryError(
                    "L1-PUBLISH-PRECONDITION-FAILED",
                    "publication fact no longer matches target",
                    failed_gates=("FACT_VERSION_MISMATCH",),
                )
            before_hash = canonical_hash(project_source(source, metadata.context))
            if (
                source.lifecycle is SourceLifecycle.DISABLED
                and target.status is ConfigLifecycle.PUBLISHED
            ):
                source.reactivate(metadata.occurred_at)
            else:
                if target.status is ConfigLifecycle.DRAFT:
                    source.versions[command.version_no] = target.validate(
                        validation_fact_id=fact.validation_fact_id,
                        discovery_fact_id=fact.discovery_fact_id,
                        occurred_at=metadata.occurred_at,
                    )
                source.publish(command.version_no, metadata.occurred_at)
            body = projection_body(project_source(source, metadata.context))
            result = CommandResult(200, body, source.etag)
            uow.sources.save(source)
            append_mutation_effects(
                uow,
                source=source,
                context=metadata.context,
                occurred_at=metadata.occurred_at,
                action="PUBLISH_CONFIG_VERSION",
                event_type="SOURCE_PUBLISHED",
                before_hash=before_hash,
                after_hash=canonical_hash(body),
                reason=None,
                payload=body,
                uuid7=self._uuid7,
                config_version_id=target.config_version_id,
            )
            uow.receipts.add(
                make_receipt(
                    metadata=metadata,
                    command_kind="PUBLISH_CONFIG_VERSION",
                    request_hash=request_hash,
                    result=result,
                )
            )
            uow.commit()
            return result
