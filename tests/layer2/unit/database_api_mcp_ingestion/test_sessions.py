from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain import IngestionSession
from data_platform.layer2.database_api_mcp_ingestion.domain.errors import (
    ConcurrencyError,
    TransitionError,
)


def session() -> IngestionSession:
    return IngestionSession(
        "org",
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        uuid4(),
        "a" * 64,
        "b" * 64,
        "1.0",
        "MONGODB_ID_ASC_SIMPLE_V1",
        "M02-TYPED-BSON-1",
        datetime.now(UTC) + timedelta(hours=1),
    )


@pytest.mark.unit
def test_session_transitions_and_fence_are_guarded() -> None:
    current = session()
    validating = current.transition(
        "VALIDATING", expected_revision=1, fencing_token=1, now=datetime.now(UTC)
    )
    reading = validating.transition(
        "READING", expected_revision=2, fencing_token=1, now=datetime.now(UTC)
    )
    with pytest.raises(TransitionError):
        reading.transition("SUCCEEDED", expected_revision=3, fencing_token=1, now=datetime.now(UTC))
    with pytest.raises(ConcurrencyError):
        reading.accept_fence(0, expected_revision=3)
