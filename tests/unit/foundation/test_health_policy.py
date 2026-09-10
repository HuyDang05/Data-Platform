"""Deterministic health aggregation and budget tests."""

from __future__ import annotations

import time
from datetime import UTC, datetime
from uuid import UUID

import pytest

from data_platform.foundation.application.ports.health import HealthProbeResult
from data_platform.foundation.application.use_cases.get_health import GetHealth
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 10, 9, 0, tzinfo=UTC)
CORRELATION_ID = UUID("c69e12db-105d-44ea-b728-c4c1d6835422")


class _Probe:
    def __init__(self, result: HealthProbeResult, *, delay: float = 0.0) -> None:
        self._result = result
        self._delay = delay

    def check(self) -> HealthProbeResult:
        if self._delay:
            time.sleep(self._delay)
        return self._result


def _build() -> ApplicationBuild:
    return ApplicationBuild(
        application_name="data-platform",
        application_version="0.1.0",
        source_revision="b" * 40,
        built_at=NOW,
        supported_migration_heads=frozenset({"f000_0001"}),
    )


def _health(
    database: HealthProbeResult,
    migration: HealthProbeResult,
    broker: HealthProbeResult,
    *,
    delay: float = 0.0,
    check_timeout: float = 0.5,
) -> GetHealth:
    return GetHealth(
        operational_database_probe=_Probe(database, delay=delay),
        migration_probe=_Probe(migration, delay=delay),
        broker_probe=_Probe(broker, delay=delay),
        build=_build(),
        clock=FixedClock(NOW),
        check_timeout_seconds=check_timeout,
        overall_timeout_seconds=1.0,
    )


@pytest.mark.unit
@pytest.mark.parametrize(
    ("database", "migration", "broker", "expected"),
    [
        (
            HealthProbeResult("up", 1),
            HealthProbeResult("compatible", 1),
            HealthProbeResult("up", 1),
            "healthy",
        ),
        (
            HealthProbeResult("up", 1),
            HealthProbeResult("compatible", 1),
            HealthProbeResult("down", 1, "BROKER_UNAVAILABLE"),
            "degraded",
        ),
        (
            HealthProbeResult("down", 1, "OPERATIONAL_DATABASE_UNAVAILABLE"),
            HealthProbeResult("unknown", 1, "MIGRATION_UNKNOWN"),
            HealthProbeResult("up", 1),
            "unhealthy",
        ),
        (
            HealthProbeResult("up", 1),
            HealthProbeResult("incompatible", 1, "MIGRATION_INCOMPATIBLE"),
            HealthProbeResult("up", 1),
            "unhealthy",
        ),
    ],
)
def test_health_policy_is_deterministic(
    database: HealthProbeResult,
    migration: HealthProbeResult,
    broker: HealthProbeResult,
    expected: str,
) -> None:
    observation = _health(database, migration, broker).execute(CORRELATION_ID)

    assert observation.status == expected
    assert observation.correlation_id == CORRELATION_ID
    assert observation.scope.worker_execution_checked is False
    assert observation.scope.crm_provisioning_checked is False


@pytest.mark.unit
def test_probes_execute_in_parallel() -> None:
    health = _health(
        HealthProbeResult("up", 80),
        HealthProbeResult("compatible", 80),
        HealthProbeResult("up", 80),
        delay=0.08,
    )

    started = time.monotonic()
    observation = health.execute(CORRELATION_ID)
    elapsed = time.monotonic() - started

    assert observation.status == "healthy"
    assert elapsed < 0.2


@pytest.mark.unit
def test_timed_out_database_probe_is_sanitized_and_unhealthy() -> None:
    health = _health(
        HealthProbeResult("up", 1),
        HealthProbeResult("compatible", 1),
        HealthProbeResult("up", 1),
        delay=0.2,
        check_timeout=0.02,
    )

    started = time.monotonic()
    observation = health.execute(CORRELATION_ID)

    assert time.monotonic() - started < 0.15
    assert observation.status == "unhealthy"
    assert observation.checks.operational_database.error_code == "OPERATIONAL_DATABASE_TIMEOUT"
    assert observation.checks.migration.error_code == "MIGRATION_TIMEOUT"
    assert observation.checks.broker.error_code == "BROKER_TIMEOUT"
