"""Application tests for source registration and idempotency."""

import pytest

from data_platform.layer1.source_registry.application.commands.register_source import RegisterSource
from data_platform.layer1.source_registry.application.models import RegisterSourceInput
from data_platform.layer1.source_registry.domain.errors import SourceRegistryError
from data_platform.layer1.source_registry.domain.identifiers import DisplayName, OwnerId, SourceKey

from .fakes import (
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
    service = RegisterSource(
        MemoryUoWFactory(state), OwnerDirectoryFake(), CredentialDirectoryFake(), UuidSequence()
    )

    created = service.execute(command(), metadata())
    replayed = service.execute(command(), metadata())

    assert created.status_code == 201
    assert created.location is not None
    assert created.etag == replayed.etag
    assert replayed.replayed is True
    assert len(state.sources) == len(state.receipts) == len(state.audits) == len(state.outbox) == 1


def test_rejects_idempotency_key_reuse_for_a_different_request() -> None:
    state = MemoryState()
    service = RegisterSource(
        MemoryUoWFactory(state), OwnerDirectoryFake(), CredentialDirectoryFake(), UuidSequence()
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
    )

    with pytest.raises(SourceRegistryError) as caught:
        service.execute(command(), metadata())

    assert caught.value.code == "L1-CREDENTIAL-NOT-AVAILABLE"
