import pytest

from data_platform.layer2.database_api_mcp_ingestion.application import ConsumeStep
from data_platform.layer2.database_api_mcp_ingestion.domain.errors import (
    ConflictError,
    IngestionRouteNotImplemented,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from tests.layer2.fixtures.database_api_mcp_ingestion.builders import (
    FixedClock,
    SequentialIds,
    command,
)


@pytest.mark.unit
def test_one_hundred_deliveries_create_one_session() -> None:
    uow = InMemoryUnitOfWorkFactory()
    consume = ConsumeStep(uow, FixedClock(), SequentialIds())
    message = command()
    results = [consume(message) for _ in range(100)]
    assert len(uow.store.sessions) == 1
    assert results[-1].duplicate and results[-1].delivery_count == 100


@pytest.mark.unit
def test_same_command_id_with_different_digest_is_quarantined() -> None:
    uow = InMemoryUnitOfWorkFactory()
    consume = ConsumeStep(uow, FixedClock(), SequentialIds())
    message = command()
    consume(message)
    changed = message.model_copy(update={"fencing_token": 2})
    with pytest.raises(ConflictError, match="COMMAND-ID-CONFLICT"):
        consume(changed)


@pytest.mark.unit
def test_wrong_tenant_binding_fails_closed() -> None:
    consume = ConsumeStep(InMemoryUnitOfWorkFactory(), FixedClock(), SequentialIds())
    message = command()
    bad_context = message.context.model_copy(update={"organization_id": "foreign"})
    with pytest.raises(Exception, match="BINDING-MISMATCH"):
        consume(message.model_copy(update={"context": bad_context}))


@pytest.mark.unit
@pytest.mark.parametrize("data_kind", ["POSTGRESQL_ROWS", "REST_API_ITEMS", "MCP_READ_RESULTS"])
def test_planned_routes_fail_before_session_or_provider_io(data_kind: str) -> None:
    uow = InMemoryUnitOfWorkFactory()
    consume = ConsumeStep(uow, FixedClock(), SequentialIds())
    message = command()
    handoff = message.source_handoff
    assert handoff is not None
    planned_asset = handoff.published_asset.model_copy(update={"data_kind": data_kind})
    planned_handoff = handoff.model_copy(update={"published_asset": planned_asset})
    with pytest.raises(
        IngestionRouteNotImplemented,
        match="L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED",
    ):
        consume(message.model_copy(update={"source_handoff": planned_handoff}))
    assert not uow.store.sessions
