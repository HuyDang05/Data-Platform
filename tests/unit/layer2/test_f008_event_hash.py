"""Event payload hash sha256-jcs-f008-event-v1."""

from __future__ import annotations

import pytest

from data_platform.layer2.domain.event_hash import EVENT_HASH_ALGORITHM, event_payload_sha256
from unit.layer2.conftest_f008 import valid_published_event


@pytest.mark.unit
def test_canonical_event_hash_is_order_independent() -> None:
    first = valid_published_event()
    second = dict(reversed(tuple(first.items())))

    assert EVENT_HASH_ALGORITHM == "sha256-jcs-f008-event-v1"
    assert event_payload_sha256(first) == event_payload_sha256(second)
    assert len(event_payload_sha256(first)) == 64


@pytest.mark.unit
def test_payload_change_changes_hash() -> None:
    original = valid_published_event()
    mutated = {**original, "asset_version": 2}

    assert event_payload_sha256(original) != event_payload_sha256(mutated)
