"""Shared deterministic M03 unit fixtures."""

from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.layer1_integration.m03_validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
)


@pytest.fixture
def now() -> datetime:
    return datetime(2026, 10, 12, tzinfo=UTC)


@pytest.fixture
def snapshot(now: datetime) -> RunSnapshot:
    return RunSnapshot(
        "org",
        UUID(int=1),
        UUID(int=2),
        "a" * 64,
        AdapterSnapshot("postgresql", "1.0", "b" * 64),
        "policy-1",
        ExecutionBudget(max_pages=2, max_items=3, max_bytes=1000),
        now,
    )
