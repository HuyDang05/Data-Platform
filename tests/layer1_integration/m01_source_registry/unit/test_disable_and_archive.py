"""Application tests for disable, revoke intent, and confirmed archival."""

from data_platform.layer1_integration.m01_source_registry.application.commands.archive_source import (
    ArchiveSource,
    ArchiveSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.create_archive_confirmation import (
    CreateArchiveConfirmation,
    CreateArchiveConfirmationInput,
)
from data_platform.layer1_integration.m01_source_registry.application.commands.disable_source import (
    DisableSource,
    DisableSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.domain.enums import SourceLifecycle
from data_platform.layer1_integration.m01_source_registry.domain.source import LogicalSource

from .fakes import MemoryState, MemoryUoWFactory, UuidSequence
from .helpers import NOW, metadata, source, uuid7


def active_source() -> LogicalSource:
    aggregate = source()
    aggregate.versions[1] = aggregate.versions[1].validate(
        validation_fact_id=uuid7(20), discovery_fact_id=uuid7(21), occurred_at=NOW
    )
    aggregate.publish(1, NOW)
    return aggregate


def test_disable_records_durable_reference_revoke_intent() -> None:
    aggregate = active_source()
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})

    result = DisableSource(MemoryUoWFactory(state), UuidSequence()).execute(
        DisableSourceInput(aggregate.source_id.value, "Credential was intentionally revoked"),
        metadata(if_match=aggregate.etag),
    )

    assert result.status_code == 202
    assert aggregate.lifecycle is SourceLifecycle.DISABLED
    assert state.outbox[-1].event_type == "REFERENCE_REVOKE_REQUESTED"
    assert state.outbox[-1].payload["reason_code"] == "SOURCE_DISABLED"


def test_archive_consumes_one_time_confirmation() -> None:
    aggregate = source()
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    factory = MemoryUoWFactory(state)
    token_result = CreateArchiveConfirmation(factory, UuidSequence()).execute(
        CreateArchiveConfirmationInput(aggregate.source_id.value), metadata(key="confirm")
    )

    result = ArchiveSource(factory, UuidSequence(200)).execute(
        ArchiveSourceInput(aggregate.source_id.value, token_result.body["confirmation_token"]),
        metadata(key="archive", if_match=aggregate.etag),
    )

    assert result.status_code == 200
    assert aggregate.lifecycle is SourceLifecycle.ARCHIVED
    assert state.confirmations[0].consumed_by == "admin-platform"
