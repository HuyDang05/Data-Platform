"""CP01 lifecycle through public application ports and deterministic fakes."""

import pytest

from data_platform.layer1.contracts.v1.source_events import ReferenceRevokeOutcomeV1
from data_platform.layer1.source_registry.application.commands.archive_source import (
    ArchiveSource,
    ArchiveSourceInput,
)
from data_platform.layer1.source_registry.application.commands.create_archive_confirmation import (
    CreateArchiveConfirmation,
    CreateArchiveConfirmationInput,
)
from data_platform.layer1.source_registry.application.commands.create_config_version import (
    CreateConfigVersion,
    CreateConfigVersionInput,
)
from data_platform.layer1.source_registry.application.commands.disable_source import (
    DisableSource,
    DisableSourceInput,
)
from data_platform.layer1.source_registry.application.commands.project_external_facts import (
    ProjectExternalFacts,
)
from data_platform.layer1.source_registry.application.commands.publish_config_version import (
    PublishConfigVersion,
    PublishConfigVersionInput,
)
from data_platform.layer1.source_registry.application.commands.register_source import RegisterSource
from data_platform.layer1.source_registry.application.models import RegisterSourceInput
from data_platform.layer1.source_registry.application.ports.facts import PublishFact
from data_platform.layer1.source_registry.domain.enums import ConfigLifecycle, SourceLifecycle
from data_platform.layer1.source_registry.domain.identifiers import DisplayName, OwnerId, SourceKey
from tests.layer1.unit.source_registry.fakes import (
    AdapterDescriptorFake,
    CredentialDirectoryFake,
    MemoryState,
    MemoryUoWFactory,
    OwnerDirectoryFake,
    PublishFactReaderFake,
    UuidSequence,
)
from tests.layer1.unit.source_registry.helpers import NOW, configuration_input, metadata, uuid7

pytestmark = pytest.mark.e2e


def test_cp01_create_publish_version_disable_revoke_and_archive() -> None:
    state = MemoryState()
    factory = MemoryUoWFactory(state)
    ids = UuidSequence()
    register = RegisterSource(
        factory,
        OwnerDirectoryFake(),
        CredentialDirectoryFake(),
        ids,
        AdapterDescriptorFake(),
    )
    create = RegisterSourceInput(
        SourceKey.parse("crm-primary"),
        DisplayName.parse("CRM Primary"),
        configuration_input(),
        OwnerId("team-integrations"),
        OwnerId("owner-crm"),
    )
    created = register.execute(create, metadata(key="register"))
    replay = register.execute(create, metadata(key="register"))
    aggregate = next(iter(state.sources.values()))
    assert replay.replayed is True
    assert created.body["source_id"] == replay.body["source_id"]

    fact = PublishFact(
        aggregate.source_id.value,
        aggregate.versions[1].config_version_id,
        uuid7(500),
        uuid7(501),
        True,
        True,
        NOW,
    )
    PublishConfigVersion(
        factory, AdapterDescriptorFake(), PublishFactReaderFake(fact), ids
    ).execute(
        PublishConfigVersionInput(aggregate.source_id.value, 1),
        metadata(key="publish", if_match=aggregate.etag),
    )
    assert aggregate.lifecycle is SourceLifecycle.ACTIVE

    CreateConfigVersion(factory, CredentialDirectoryFake(), ids, AdapterDescriptorFake()).execute(
        CreateConfigVersionInput(
            aggregate.source_id.value, configuration_input(), "Prepare next scope"
        ),
        metadata(key="config-v2", if_match=aggregate.etag),
    )
    assert aggregate.versions[1].status is ConfigLifecycle.PUBLISHED
    assert aggregate.versions[2].status is ConfigLifecycle.DRAFT

    disabled = DisableSource(factory, ids).execute(
        DisableSourceInput(aggregate.source_id.value, "Source retired by platform owner"),
        metadata(key="disable"),
    )
    intent_id = state.outbox[-1].payload["intent_id"]
    outcome = ReferenceRevokeOutcomeV1(
        outcome_id=uuid7(600),
        intent_id=intent_id,
        source_id=aggregate.source_id.value,
        status="REVOKED",
        correlation_id=disabled.body["correlation_id"],
        occurred_at=NOW,
    )
    ProjectExternalFacts(factory).revoke_outcome(outcome)
    assert aggregate.lifecycle is SourceLifecycle.DISABLED
    assert state.revoke_outcomes[outcome.intent_id].status == "REVOKED"

    confirmation = CreateArchiveConfirmation(factory, ids).execute(
        CreateArchiveConfirmationInput(aggregate.source_id.value), metadata(key="confirm")
    )
    ArchiveSource(factory, ids).execute(
        ArchiveSourceInput(aggregate.source_id.value, confirmation.body["confirmation_token"]),
        metadata(key="archive"),
    )
    assert aggregate.lifecycle is SourceLifecycle.ARCHIVED
    assert len(state.audits) == 5
    assert len(state.outbox) == 5
