"""Sanitized PostgreSQL and Redis health probe adapters."""

from __future__ import annotations

import time
from typing import Literal

from neo4j import Driver
from pydantic import SecretStr
from redis import Redis
from sqlalchemy import Engine, text

from data_platform.foundation.application.ports.health import HealthProbeResult
from data_platform.foundation.application.use_cases.check_migration import CheckMigration

CatalogCapability = Literal[
    "NOT_CONFIGURED", "NOT_MIGRATED", "WAITING_FOR_DEPENDENCY", "DEGRADED", "AVAILABLE"
]


def _duration_ms(started: float) -> int:
    return min(5000, max(0, round((time.monotonic() - started) * 1000)))


class OperationalDatabaseProbe:
    """Run one bounded operational database query without exposing connection details."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def check(self) -> HealthProbeResult:
        started = time.monotonic()
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            return HealthProbeResult(
                "down", _duration_ms(started), "OPERATIONAL_DATABASE_UNAVAILABLE"
            )
        return HealthProbeResult("up", _duration_ms(started))


class MigrationCompatibilityProbe:
    """Compare all current foundation revisions with the immutable build identity."""

    def __init__(self, check_migration: CheckMigration) -> None:
        self._check_migration = check_migration

    def check(self) -> HealthProbeResult:
        started = time.monotonic()
        result = self._check_migration.execute()
        if result.status == "unknown":
            return HealthProbeResult("unknown", _duration_ms(started), "MIGRATION_UNKNOWN")
        if result.status == "incompatible":
            return HealthProbeResult(
                "incompatible", _duration_ms(started), "MIGRATION_INCOMPATIBLE"
            )
        return HealthProbeResult("compatible", _duration_ms(started))


class RedisPingProbe:
    """Issue a finite Redis PING and return only allowlisted status data."""

    def __init__(self, broker_url: SecretStr, *, timeout_seconds: float) -> None:
        self._broker_url = broker_url
        self._timeout_seconds = timeout_seconds

    def check(self) -> HealthProbeResult:
        started = time.monotonic()
        client = Redis.from_url(
            self._broker_url.get_secret_value(),
            socket_connect_timeout=self._timeout_seconds,
            socket_timeout=self._timeout_seconds,
        )
        try:
            if client.ping() is not True:
                return HealthProbeResult("down", _duration_ms(started), "BROKER_UNAVAILABLE")
        except Exception:
            return HealthProbeResult("down", _duration_ms(started), "BROKER_UNAVAILABLE")
        finally:
            client.close()
        return HealthProbeResult("up", _duration_ms(started))


class Neo4jPingProbe:
    """Run a bounded connectivity check and expose no URI, credentials, or driver detail."""

    def __init__(self, driver: Driver | None, *, configured: bool) -> None:
        self._driver = driver
        self._configured = configured

    def check(self) -> HealthProbeResult:
        started = time.monotonic()
        if not self._configured:
            return HealthProbeResult("unknown", _duration_ms(started), "GRAPH_NOT_CONFIGURED")
        if self._driver is None:
            return HealthProbeResult("unknown", _duration_ms(started), "GRAPH_WAITING_FOR_L3_M04")
        try:
            self._driver.verify_connectivity()
        except Exception:
            return HealthProbeResult("down", _duration_ms(started), "GRAPH_UNAVAILABLE")
        return HealthProbeResult("up", _duration_ms(started))


def catalog_capability(
    engine: Engine | None, *, configured: bool, migrated: bool
) -> CatalogCapability:
    """Return a sanitized M04 capability without leaking connection or schema details."""
    if not configured:
        return "NOT_CONFIGURED"
    if not migrated:
        return "NOT_MIGRATED"
    if engine is None:
        return "WAITING_FOR_DEPENDENCY"
    started = time.monotonic()
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return "DEGRADED"
    _duration_ms(started)
    return "AVAILABLE"
