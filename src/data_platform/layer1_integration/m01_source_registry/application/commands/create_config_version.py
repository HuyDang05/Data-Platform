"""Create the next immutable DRAFT configuration version."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from data_platform.layer1_integration.m01_source_registry.application.authorization import (
    require_write,
)
from data_platform.layer1_integration.m01_source_registry.application.commands._adapter_pin import (
    pin_for_new_config,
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
    ConfigurationInput,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorReader,
    CredentialDirectory,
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
from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    CredentialBinding,
    SourceConfiguration,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import ConfigLifecycle
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.policies import (
    validate_configuration,
)
from data_platform.layer1_integration.m01_source_registry.domain.source import SourceConfigVersion


@dataclass(frozen=True, slots=True)
class CreateConfigVersionInput:
    source_id: UUID
    configuration: ConfigurationInput
    change_summary: str


class CreateConfigVersion:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        credentials: CredentialDirectory,
        uuid7: Uuid7Generator,
        adapters: AdapterDescriptorReader,
    ) -> None:
        self._uow_factory = uow_factory
        self._credentials = credentials
        self._uuid7 = uuid7
        self._adapters = adapters

    def execute(
        self, command: CreateConfigVersionInput, metadata: CommandMetadata
    ) -> CommandResult:
        require_write(metadata.context)
        require_connector_action(self._adapters, command.configuration.source_type, "CREATE_SOURCE")
        fact = self._credentials.get_credential(command.configuration.credential_ref_id)
        if (
            fact is None
            or not fact.active
            or fact.organization_id != metadata.context.organization_id
        ):
            raise SourceRegistryError(
                "L1-CREDENTIAL-NOT-AVAILABLE", "credential reference is not available", status=422
            )
        adapter_pin = pin_for_new_config(
            self._adapters,
            command.configuration.source_type,
            command.configuration.adapter_pin,
        )
        configuration = SourceConfiguration(
            source_type=command.configuration.source_type,
            endpoint=command.configuration.endpoint,
            scope=command.configuration.scope,
            credential=CredentialBinding(fact.reference_id, fact.credential_type, fact.revision),
            tls_profile_ref=command.configuration.tls_profile_ref,
            adapter_pin=adapter_pin,
            discovery_policy=command.configuration.discovery_policy or {},
        )
        validate_configuration(configuration)
        request_hash = canonical_hash(command)
        with self._uow_factory() as uow:
            replay = find_replay(
                uow.receipts,
                metadata=metadata,
                command_kind="CREATE_CONFIG_VERSION",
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
            version_no = max(source.versions) + 1
            config = SourceConfigVersion(
                config_version_id=self._uuid7(),
                source_id=source.source_id,
                organization_id=source.organization_id,
                version_no=version_no,
                status=ConfigLifecycle.DRAFT,
                configuration=configuration,
                canonical_hash=canonical_hash(configuration),
                change_summary=command.change_summary,
                created_by=metadata.context.principal_id,
                created_at=metadata.occurred_at,
            )
            source.add_config(config, metadata.occurred_at)
            projection = project_source(source, metadata.context)
            body = projection_body(projection)
            result = CommandResult(201, body, source.etag)
            uow.sources.save(source)
            append_mutation_effects(
                uow,
                source=source,
                context=metadata.context,
                occurred_at=metadata.occurred_at,
                action="CREATE_CONFIG_VERSION",
                event_type="CONFIG_VERSION_CREATED",
                before_hash=before_hash,
                after_hash=canonical_hash(body),
                reason=command.change_summary,
                payload={"source_id": str(source.source_id.value), "version_no": version_no},
                uuid7=self._uuid7,
                config_version_id=config.config_version_id,
            )
            uow.receipts.add(
                make_receipt(
                    metadata=metadata,
                    command_kind="CREATE_CONFIG_VERSION",
                    request_hash=request_hash,
                    result=result,
                )
            )
            uow.commit()
            return result
