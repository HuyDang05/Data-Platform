"""Optimistic concurrency and outbox locking statement tests."""

from unittest.mock import MagicMock

import pytest

from data_platform.layer1_integration.m01_source_registry.application.commands.update_source import (
    UpdateSource,
    UpdateSourceInput,
)
from data_platform.layer1_integration.m01_source_registry.domain.errors import SourceRegistryError
from data_platform.layer1_integration.m01_source_registry.domain.identifiers import DisplayName
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.outbox_repository import (
    SqlOutboxStore,
)
from tests.layer1_integration.m01_source_registry.unit.fakes import (
    MemoryState,
    MemoryUoWFactory,
    OwnerDirectoryFake,
    UuidSequence,
)
from tests.layer1_integration.m01_source_registry.unit.helpers import NOW, metadata, source

pytestmark = pytest.mark.integration


def test_only_first_competing_etag_update_wins() -> None:
    aggregate = source()
    stale = aggregate.etag
    state = MemoryState(sources={("acme-data", aggregate.source_id.value): aggregate})
    service = UpdateSource(MemoryUoWFactory(state), OwnerDirectoryFake(), UuidSequence())
    service.execute(
        UpdateSourceInput(aggregate.source_id.value, DisplayName.parse("First Winner")),
        metadata(key="first", if_match=stale),
    )

    with pytest.raises(SourceRegistryError) as caught:
        service.execute(
            UpdateSourceInput(aggregate.source_id.value, DisplayName.parse("Second Loser")),
            metadata(key="second", if_match=stale),
        )
    assert caught.value.code == "L1-VERSION-CONFLICT"
    assert aggregate.display_name.value == "First Winner"


def test_outbox_claim_uses_skip_locked() -> None:
    session = MagicMock()
    session.execute.return_value.scalars.return_value = []
    SqlOutboxStore(session).lease(NOW)
    statement = session.execute.call_args.args[0]
    sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
    assert "FOR UPDATE" in sql
