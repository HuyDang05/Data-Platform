import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain.errors import IngestionError
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.messaging.dispatcher import (
    StatusOutboxDispatcher,
)
from data_platform.layer2.database_api_mcp_ingestion.infrastructure.messaging.serialization import (
    serialize_safe_mapping,
)


@pytest.mark.integration
def test_status_outbox_is_bounded_and_reference_only() -> None:
    published: list[bytes] = []
    dispatcher = StatusOutboxDispatcher(published.append)
    payload = serialize_safe_mapping({"artifact_id": "id", "checkpoint_id": "cp"})
    assert dispatcher.dispatch([payload] * 250, limit=100) == 100
    assert len(published) == 100
    with pytest.raises(IngestionError, match="PROHIBITED-PAYLOAD"):
        serialize_safe_mapping({"raw_document": {"private": True}})
