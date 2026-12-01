"""M01 rejects direct commands using the M02-owned capability decision port."""

import pytest

from data_platform.layer1_integration.m01_source_registry.application.commands.register_source import (
    RegisterSource,
)
from data_platform.layer1_integration.m01_source_registry.application.models import (
    RegisterSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import (
    DisplayName,
    OwnerId,
    SourceKey,
)

from .fakes import (
    AdapterDescriptorFake,
    CredentialDirectoryFake,
    MemoryState,
    MemoryUoWFactory,
    OwnerDirectoryFake,
    UuidSequence,
)
from .helpers import configuration_input, metadata


def test_register_source_is_denied_before_persistence_for_catalog_only_connector() -> None:
    state = MemoryState()
    policy = AdapterDescriptorFake(
        policy_allowed=False,
        policy_code="L1-CONNECTOR-CATALOG-ONLY",
    )
    service = RegisterSource(
        MemoryUoWFactory(state),
        OwnerDirectoryFake(),
        CredentialDirectoryFake(),
        UuidSequence(),
        policy,
    )
    command = RegisterSourceInput(
        SourceKey.parse("external-postgresql"),
        DisplayName.parse("External PostgreSQL"),
        configuration_input(),
        OwnerId("team-integrations"),
        OwnerId("owner-data"),
    )

    with pytest.raises(SourceRegistryError) as caught:
        service.execute(command, metadata())

    assert caught.value.code == "L1-CONNECTOR-CATALOG-ONLY"
    assert caught.value.status == 422
    assert not state.sources and not state.receipts and not state.audits and not state.outbox
