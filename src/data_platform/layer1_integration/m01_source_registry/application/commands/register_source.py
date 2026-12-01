"""Register a logical source and its immutable version 1 configuration."""

from __future__ import annotations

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
    RegisterSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorReader,
    CredentialDirectory,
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
from data_platform.layer1_integration.m01_source_registry.domain.configuration import (
    CredentialBinding,
    SourceConfiguration,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    ConfigLifecycle,
    SourceLifecycle,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.events import AuditFact, OutboxFact
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    OrganizationId,
    SourceId,
)
from data_platform.layer1_integration.m01_source_registry.domain.policies import (
    validate_configuration,
)
from data_platform.layer1_integration.m01_source_registry.domain.source import (
    LogicalSource,
    SourceConfigVersion,
)


class RegisterSource:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        owners: OwnerDirectory,
        credentials: CredentialDirectory,
        uuid7: Uuid7Generator,
        adapters: AdapterDescriptorReader,
    ) -> None:
        self._uow_factory = uow_factory
        self._owners = owners
        self._credentials = credentials
        self._uuid7 = uuid7
        self._adapters = adapters

    def execute(self, command: RegisterSourceInput, metadata: CommandMetadata) -> CommandResult:
        require_write(metadata.context)
        require_connector_action(self._adapters, command.configuration.source_type, "CREATE_SOURCE")
        organization_id = metadata.context.organization_id
        owner_ids = [command.technical_owner_id]
        if command.business_owner_id is not None:
            owner_ids.append(command.business_owner_id)
        for owner_id in owner_ids:
            fact = self._owners.get_owner(owner_id.value)
            if fact is None or not fact.active or fact.organization_id != organization_id:
                raise SourceRegistryError("L1-FORBIDDEN", "owner is not available", status=403)
        credential = self._credentials.get_credential(command.configuration.credential_ref_id)
        if (
            credential is None
            or not credential.active
            or credential.organization_id != organization_id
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
            credential=CredentialBinding(
                credential.reference_id, credential.credential_type, credential.revision
            ),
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
                command_kind="REGISTER_SOURCE",
                request_hash=request_hash,
            )
            if replay is not None:
                return replay
            if uow.sources.key_exists(organization_id, command.source_key.value):
                raise SourceRegistryError(
                    "L1-SOURCE-KEY-DUPLICATE", "source key is unavailable in this organization"
                )
            source_id = SourceId(self._uuid7())
            config_id = self._uuid7()
            config = SourceConfigVersion(
                config_version_id=config_id,
                source_id=source_id,
                organization_id=OrganizationId(organization_id),
                version_no=1,
                status=ConfigLifecycle.DRAFT,
                configuration=configuration,
                canonical_hash=canonical_hash(configuration),
                change_summary=command.change_summary,
                created_by=metadata.context.principal_id,
                created_at=metadata.occurred_at,
            )
            source = LogicalSource(
                source_id=source_id,
                organization_id=OrganizationId(organization_id),
                source_key=command.source_key,
                display_name=command.display_name,
                source_type=configuration.source_type,
                technical_owner_id=command.technical_owner_id,
                business_owner_id=command.business_owner_id,
                lifecycle=SourceLifecycle.DRAFT,
                row_version=1,
                created_at=metadata.occurred_at,
                updated_at=metadata.occurred_at,
                versions={1: config},
            )
            result = CommandResult(
                status_code=201,
                body=projection_body(project_source(source, metadata.context)),
                etag=source.etag,
                location=f"/api/v1/sources/{source_id.value}",
            )
            audit_id = self._uuid7()
            event_id = self._uuid7()
            uow.sources.add(source)
            uow.audit.append(
                AuditFact(
                    audit_id,
                    organization_id,
                    source_id.value,
                    metadata.context.principal_id,
                    "REGISTER_SOURCE",
                    "COMMITTED",
                    None,
                    canonical_hash(result.body),
                    command.change_summary,
                    metadata.context.request_id,
                    metadata.context.correlation_id,
                    metadata.occurred_at,
                )
            )
            uow.outbox.append(
                OutboxFact(
                    event_id,
                    organization_id,
                    source_id.value,
                    config_id,
                    "SOURCE_CREATED",
                    result.body,
                    metadata.context.request_id,
                    metadata.context.correlation_id,
                    None,
                    metadata.occurred_at,
                )
            )
            uow.receipts.add(
                make_receipt(
                    metadata=metadata,
                    command_kind="REGISTER_SOURCE",
                    request_hash=request_hash,
                    result=result,
                )
            )
            uow.commit()
            return result
