"""Application tests for source registration and idempotency."""

import pytest

from data_platform.layer1_integration.m01_source_registry.application.commands.register_source import (
    RegisterSource,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    ConfigurationInput,
    RegisterSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.ports.facts import (
    AdapterDescriptorStatus,
)
from data_platform.layer1_integration.m01_source_registry.domain.endpoints import (
    GoogleDriveEndpoint,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import (
    CredentialType,
    SourceType,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OwnerId,
    SourceKey,
)
from data_platform.layer1_integration.m01_source_registry.domain.scopes import GoogleDriveScope

from .fakes import (
    AdapterDescriptorFake,
    CredentialDirectoryFake,
    MemoryState,
    MemoryUoWFactory,
    OwnerDirectoryFake,
    UuidSequence,
)
from .helpers import configuration_input, metadata


def command(*, display_name: str = "CRM Primary") -> RegisterSourceInput:
    return RegisterSourceInput(
        SourceKey.parse("crm-primary"),
        DisplayName.parse(display_name),
        configuration_input(),
        OwnerId("team-integrations"),
        OwnerId("owner-crm"),
    )


def test_registers_source_and_replays_same_command_once() -> None:
    state = MemoryState()
    adapters = AdapterDescriptorFake()
    service = RegisterSource(
        MemoryUoWFactory(state),
        OwnerDirectoryFake(),
        CredentialDirectoryFake(),
        UuidSequence(),
        adapters,
    )

    created = service.execute(command(), metadata())
    replayed = service.execute(command(), metadata())

    assert created.status_code == 201
    assert created.location is not None
    assert created.etag == replayed.etag
    assert replayed.replayed is True
    persisted = next(iter(state.sources.values())).versions[1].configuration.adapter_pin
    assert persisted is not None and persisted.version == "1.0.0"
    assert adapters.factory_calls == 0
    assert len(state.sources) == len(state.receipts) == len(state.audits) == len(state.outbox) == 1


def test_rejects_idempotency_key_reuse_for_a_different_request() -> None:
    state = MemoryState()
    service = RegisterSource(
        MemoryUoWFactory(state),
        OwnerDirectoryFake(),
        CredentialDirectoryFake(),
        UuidSequence(),
        AdapterDescriptorFake(),
    )
    service.execute(command(), metadata())

    with pytest.raises(SourceRegistryError, match="idempotency") as caught:
        service.execute(command(display_name="CRM Renamed"), metadata())

    assert caught.value.code == "L1-IDEMPOTENCY-CONFLICT"


def test_rejects_credential_from_another_organization() -> None:
    service = RegisterSource(
        MemoryUoWFactory(MemoryState()),
        OwnerDirectoryFake(),
        CredentialDirectoryFake(organization_id="other-org"),
        UuidSequence(),
        AdapterDescriptorFake(),
    )

    with pytest.raises(SourceRegistryError) as caught:
        service.execute(command(), metadata())

    assert caught.value.code == "L1-CREDENTIAL-NOT-AVAILABLE"


def test_adapter_failure_is_atomic_before_draft_construction() -> None:
    state = MemoryState()
    service = RegisterSource(
        MemoryUoWFactory(state),
        OwnerDirectoryFake(),
        CredentialDirectoryFake(),
        UuidSequence(),
        AdapterDescriptorFake(AdapterDescriptorStatus.DISABLED),
    )
    with pytest.raises(SourceRegistryError, match="not enabled"):
        service.execute(command(), metadata())
    assert not state.sources and not state.receipts and not state.outbox


def test_google_drive_contract_persists_without_credential_material() -> None:
    state = MemoryState()
    service = RegisterSource(
        MemoryUoWFactory(state),
        OwnerDirectoryFake(),
        CredentialDirectoryFake(credential_type=CredentialType.SERVICE_ACCOUNT),
        UuidSequence(),
        AdapterDescriptorFake(),
    )
    request = RegisterSourceInput(
        SourceKey.parse("drive-documents"),
        DisplayName.parse("Drive Documents"),
        ConfigurationInput(
            SourceType.GOOGLE_DRIVE,
            GoogleDriveEndpoint(shared_drive_id="shared-drive-1"),
            GoogleDriveScope(
                ("folder-1",),
                (
                    "application/pdf",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    "text/plain",
                ),
                True,
                recursive=True,
                include_shortcuts=False,
                max_depth=20,
            ),
            configuration_input().credential_ref_id,
        ),
        OwnerId("team-integrations"),
        OwnerId("owner-crm"),
    )

    created = service.execute(request, metadata(key="drive-create"))

    persisted = next(iter(state.sources.values())).versions[1].configuration
    assert created.status_code == 201
    assert persisted.source_type is SourceType.GOOGLE_DRIVE
    assert persisted.credential.credential_type is CredentialType.SERVICE_ACCOUNT
    assert persisted.endpoint.shared_drive_id == "shared-drive-1"
    assert persisted.scope.max_depth == 20
