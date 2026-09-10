"""Sanitized PostgreSQL and Redis health probe adapters."""

from __future__ import annotations

import time

from redis import Redis
from sqlalchemy import Engine, text

from data_platform.foundation.application.ports.health import HealthProbeResult
from data_platform.shared.kernel.build import ApplicationBuild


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

    def __init__(self, engine: Engine, build: ApplicationBuild) -> None:
        self._engine = engine
        self._build = build

    def check(self) -> HealthProbeResult:
        started = time.monotonic()
        try:
            with self._engine.connect() as connection:
                current_heads = connection.execute(
                    text("SELECT version_num FROM public.alembic_version_foundation")
                ).scalars()
                heads = frozenset(str(head) for head in current_heads)
        except Exception:
            return HealthProbeResult("unknown", _duration_ms(started), "MIGRATION_UNKNOWN")
        if not self._build.supports_migration_heads(heads):
            return HealthProbeResult(
                "incompatible", _duration_ms(started), "MIGRATION_INCOMPATIBLE"
            )
        return HealthProbeResult("compatible", _duration_ms(started))


class RedisPingProbe:
    """Issue a finite Redis PING and return only allowlisted status data."""

    def __init__(self, broker_url: str, *, timeout_seconds: float) -> None:
        self._broker_url = broker_url
        self._timeout_seconds = timeout_seconds

    def check(self) -> HealthProbeResult:
        started = time.monotonic()
        client = Redis.from_url(
            self._broker_url,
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
