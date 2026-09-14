"""Bounded read-only PostgreSQL connection-test adapter."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime

import psycopg

from data_platform.layer1.application.ports.connector import ConnectionTestObservation
from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    DependencyUnavailableError,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.domain.metadata import TechnicalAssetObservation
from data_platform.layer1.domain.scope import DiscoveryScope, ScopeEffect
from data_platform.layer1.domain.source import SourceConfiguration
from data_platform.shared.kernel.clock import Clock


class DirectPostgresqlConnector:
    def __init__(self, clock: Clock, *, max_connect_seconds: int = 5) -> None:
        if not 1 <= max_connect_seconds <= 5:
            raise ValueError("connect timeout must be within five seconds")
        self._clock = clock
        self._max_connect_seconds = max_connect_seconds

    def test_connection(
        self,
        configuration: SourceConfiguration,
        credential: ResolvedPostgresqlCredential,
        scope: DiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> ConnectionTestObservation:
        remaining = (deadline_at - self._clock.now()).total_seconds()
        if remaining <= 0:
            raise DependencyUnavailableError("Connection test deadline was exceeded")
        connect_timeout = max(1, min(self._max_connect_seconds, math.ceil(remaining)))
        try:
            with psycopg.connect(
                host=configuration.host,
                port=configuration.port,
                dbname=configuration.database_name,
                user=credential.username,
                password=credential.password,
                sslmode=configuration.ssl_mode.value,
                connect_timeout=connect_timeout,
                options="-c default_transaction_read_only=on",
                autocommit=False,
            ) as connection:
                identity = connection.execute(
                    "SELECT current_database(), current_setting('server_version')"
                ).fetchone()
                if identity is None or str(identity[0]) != configuration.database_name:
                    raise ConfigurationError("Connected database does not match configuration")
                schemas = sorted(
                    {
                        rule.schema_pattern
                        for rule in scope.rules
                        if rule.effect is ScopeEffect.ALLOW
                        and "*" not in rule.schema_pattern
                        and "?" not in rule.schema_pattern
                    }
                ) or ["public"]
                for schema_name in schemas:
                    privileges = connection.execute(
                        "SELECT has_schema_privilege(current_user, %s, 'USAGE'), "
                        "has_table_privilege(current_user, 'pg_catalog.pg_class', 'SELECT'), "
                        "has_table_privilege(current_user, 'pg_catalog.pg_attribute', 'SELECT')",
                        (schema_name,),
                    ).fetchone()
                    if privileges is None or not all(bool(value) for value in privileges):
                        raise SourcePermissionError()
                return ConnectionTestObservation(
                    database_name=str(identity[0]),
                    server_version=str(identity[1]) if identity[1] is not None else None,
                    tested_at=self._clock.now(),
                )
        except psycopg.errors.InvalidPassword:
            raise SourceAuthenticationError() from None
        except psycopg.errors.InsufficientPrivilege:
            raise SourcePermissionError() from None
        except psycopg.errors.InvalidCatalogName:
            raise ConfigurationError("Configured database is not available") from None
        except psycopg.OperationalError:
            raise DependencyUnavailableError() from None

    def collect_metadata(
        self,
        configuration: SourceConfiguration,
        credential: ResolvedPostgresqlCredential,
        scope: DiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> Sequence[TechnicalAssetObservation]:
        raise NotImplementedError("metadata collection is implemented in F001 Phase 7")
