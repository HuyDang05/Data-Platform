from datetime import datetime

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.discovery import (
    DiscoveryCheckpoint,
    PageIdentity,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.errors import (
    BudgetExceeded,
    CorruptReplay,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.values import RunSnapshot


@pytest.mark.unit
def test_page_replay_corruption_and_budget(snapshot: RunSnapshot, now: datetime) -> None:
    del now
    checkpoint = DiscoveryCheckpoint().accept(
        PageIdentity("p1", 1, "a" * 64, 2, 100), budget=snapshot.budget
    )
    assert (
        checkpoint.accept(PageIdentity("p1", 1, "a" * 64, 2, 100), budget=snapshot.budget)
        == checkpoint
    )
    with pytest.raises(CorruptReplay):
        checkpoint.accept(PageIdentity("p1", 1, "b" * 64, 2, 100), budget=snapshot.budget)
    with pytest.raises(BudgetExceeded):
        checkpoint.accept(PageIdentity("p2", 2, "c" * 64, 2, 100), budget=snapshot.budget)
