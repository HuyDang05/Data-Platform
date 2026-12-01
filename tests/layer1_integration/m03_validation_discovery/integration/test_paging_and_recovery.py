import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.discovery import (
    DiscoveryCheckpoint,
    PageIdentity,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.errors import CorruptReplay
from data_platform.layer1_integration.m03_validation_discovery.domain.values import ExecutionBudget


@pytest.mark.integration
def test_redelivery_is_noop_and_changed_page_is_corruption() -> None:
    budget = ExecutionBudget()
    page = PageIdentity("page", 1, "a" * 64, 1, 100)
    checkpoint = DiscoveryCheckpoint().accept(page, budget=budget)
    assert checkpoint.accept(page, budget=budget) == checkpoint
    with pytest.raises(CorruptReplay):
        checkpoint.accept(PageIdentity("page", 1, "b" * 64, 1, 100), budget=budget)
