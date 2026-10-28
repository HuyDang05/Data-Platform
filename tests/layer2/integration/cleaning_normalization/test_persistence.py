from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer2.cleaning_normalization.domain import NormalizationSession, SessionState
from data_platform.layer2.cleaning_normalization.infrastructure.db import InMemoryNormalizationStore


def test_semantic_effect_is_unique_and_session_updates_use_cas() -> None:
    store = InMemoryNormalizationStore()
    session = NormalizationSession(
        "org",
        UUID(int=1),
        "a" * 64,
        SessionState.RECEIVED,
        1,
        0,
        datetime(2027, 1, 1, tzinfo=UTC),
    )
    store.add_session(session)
    with pytest.raises(ValueError, match="semantic effect"):
        store.add_session(session)
    advanced = session.transition(SessionState.RESOLVING_INPUT, fence=1)
    store.save_session(advanced, expected_revision=0)
    with pytest.raises(ValueError, match="stale"):
        store.save_session(advanced, expected_revision=0)
