"""Bounded parallel health observation use case."""

from __future__ import annotations

import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor, wait
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from data_platform.foundation.application.ports.health import HealthProbe, HealthProbeResult
from data_platform.foundation.contracts.health import (
    ApplicationBuild,
    DependencyCheck,
    HealthChecks,
    HealthObservation,
    HealthScope,
)
from data_platform.shared.kernel.build import ApplicationBuild as KernelApplicationBuild
from data_platform.shared.kernel.clock import Clock

ProbeName = Literal["operational_database", "migration", "broker"]


@dataclass(frozen=True, slots=True)
class _ProbeDefinition:
    name: ProbeName
    probe: HealthProbe
    failure_status: Literal["down", "unknown"]
    unavailable_code: str
    timeout_code: str


class GetHealth:
    """Observe the fixed readiness scope without blocking beyond configured budgets."""

    def __init__(
        self,
        *,
        operational_database_probe: HealthProbe,
        migration_probe: HealthProbe,
        broker_probe: HealthProbe,
        build: KernelApplicationBuild,
        clock: Clock,
        check_timeout_seconds: float,
        overall_timeout_seconds: float,
        layer3_curated_status: Literal[
            "NOT_CONFIGURED", "WAITING_FOR_L3_M04", "AVAILABLE"
        ] = "NOT_CONFIGURED",
        layer3_graph_status: Literal[
            "NOT_CONFIGURED", "WAITING_FOR_L3_M04", "GRAPH_UNAVAILABLE", "AVAILABLE"
        ]
        | Callable[
            [], Literal["NOT_CONFIGURED", "WAITING_FOR_L3_M04", "GRAPH_UNAVAILABLE", "AVAILABLE"]
        ] = "NOT_CONFIGURED",
        layer3_catalog_status: Literal[
            "NOT_CONFIGURED", "NOT_MIGRATED", "WAITING_FOR_DEPENDENCY", "DEGRADED", "AVAILABLE"
        ] = "NOT_CONFIGURED",
        layer3_catalog_publish_to_receipt_lag_ms: int | None = None,
        layer3_catalog_publish_to_current_lag_ms: int | None = None,
        layer3_catalog_store_health: dict[str, Literal["NOT_CONFIGURED", "UP", "DEGRADED", "DOWN"]]
        | None = None,
    ) -> None:
        if not 0 < check_timeout_seconds <= overall_timeout_seconds <= 5:
            raise ValueError("health budgets require 0 < check timeout <= overall timeout <= 5")
        self._definitions = (
            _ProbeDefinition(
                "operational_database",
                operational_database_probe,
                "down",
                "OPERATIONAL_DATABASE_UNAVAILABLE",
                "OPERATIONAL_DATABASE_TIMEOUT",
            ),
            _ProbeDefinition(
                "migration",
                migration_probe,
                "unknown",
                "MIGRATION_UNKNOWN",
                "MIGRATION_TIMEOUT",
            ),
            _ProbeDefinition(
                "broker",
                broker_probe,
                "down",
                "BROKER_UNAVAILABLE",
                "BROKER_TIMEOUT",
            ),
        )
        self._build = build
        self._clock = clock
        self._check_timeout_seconds = check_timeout_seconds
        self._overall_timeout_seconds = overall_timeout_seconds
        self._layer3_curated_status = layer3_curated_status
        self._layer3_graph_status = layer3_graph_status
        self._layer3_catalog_status = layer3_catalog_status
        self._layer3_catalog_publish_to_receipt_lag_ms = layer3_catalog_publish_to_receipt_lag_ms
        self._layer3_catalog_publish_to_current_lag_ms = layer3_catalog_publish_to_current_lag_ms
        self._layer3_catalog_store_health = layer3_catalog_store_health or {}

    def execute(self, correlation_id: UUID) -> HealthObservation:
        started = time.monotonic()
        executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="health-probe")
        futures: dict[Future[HealthProbeResult], _ProbeDefinition] = {
            executor.submit(definition.probe.check): definition for definition in self._definitions
        }
        wait_budget = min(self._check_timeout_seconds, self._overall_timeout_seconds)
        _, pending = wait(futures, timeout=wait_budget)
        checks: dict[ProbeName, DependencyCheck] = {}
        timeout_duration = min(5000, max(0, round(wait_budget * 1000)))
        try:
            for future, definition in futures.items():
                if future in pending:
                    future.cancel()
                    checks[definition.name] = DependencyCheck(
                        status=definition.failure_status,
                        duration_ms=timeout_duration,
                        error_code=definition.timeout_code,
                    )
                    continue
                checks[definition.name] = self._completed_check(future, definition)
        finally:
            executor.shutdown(wait=False, cancel_futures=True)
        if time.monotonic() - started > self._overall_timeout_seconds:
            raise RuntimeError("health observation exceeded its overall budget")
        fixed_checks = HealthChecks(
            operational_database=checks["operational_database"],
            migration=checks["migration"],
            broker=checks["broker"],
        )
        return HealthObservation(
            schema_version="1.0",
            producer="data-platform-api",
            status=self._aggregate(fixed_checks),
            application=ApplicationBuild.from_build(self._build),
            observed_at=self._clock.now(),
            correlation_id=correlation_id,
            checks=fixed_checks,
            scope=HealthScope(
                worker_execution_checked=False,
                layer3_curated_status=self._layer3_curated_status,
                layer3_graph_status=(
                    self._layer3_graph_status()
                    if callable(self._layer3_graph_status)
                    else self._layer3_graph_status
                ),
                layer3_catalog_status=self._layer3_catalog_status,
                layer3_catalog_publish_to_receipt_lag_ms=(
                    self._layer3_catalog_publish_to_receipt_lag_ms
                ),
                layer3_catalog_publish_to_current_lag_ms=(
                    self._layer3_catalog_publish_to_current_lag_ms
                ),
                layer3_catalog_store_health=self._layer3_catalog_store_health,
            ),
        )

    @staticmethod
    def _completed_check(
        future: Future[HealthProbeResult], definition: _ProbeDefinition
    ) -> DependencyCheck:
        try:
            result = future.result()
        except Exception:
            return DependencyCheck(
                status=definition.failure_status,
                duration_ms=0,
                error_code=definition.unavailable_code,
            )
        return DependencyCheck(
            status=result.status,
            duration_ms=result.duration_ms,
            error_code=result.error_code,
        )

    @staticmethod
    def _aggregate(checks: HealthChecks) -> Literal["healthy", "degraded", "unhealthy"]:
        if checks.operational_database.status != "up":
            return "unhealthy"
        if checks.migration.status != "compatible":
            return "unhealthy"
        if checks.broker.status != "up":
            return "degraded"
        return "healthy"
