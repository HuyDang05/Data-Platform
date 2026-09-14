"""US2 direct PostgreSQL connection-test adapter behavior."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import MagicMock
from uuid import UUID

import psycopg
import pytest

from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    DependencyUnavailableError,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import SourceConfiguration, SslMode
from data_platform.layer1.infrastructure.postgres.connector import DirectPostgresqlConnector
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")


def _configuration() -> SourceConfiguration:
    return SourceConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        host="crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by="local-developer",
        created_at=NOW,
    )


def _scope() -> DiscoveryScope:
    return DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by="local-developer",
        created_at=NOW,
    )


def _connection(database: str = "crm_dev", *, permitted: bool = True) -> MagicMock:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.side_effect = [
        MagicMock(fetchone=MagicMock(return_value=(database, "17.11"))),
        MagicMock(fetchone=MagicMock(return_value=(permitted, permitted, permitted))),
    ]
    return connection


@pytest.mark.integration
def test_connection_probe_uses_exact_database_and_read_only_catalog_checks(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = _connection()
    connect = MagicMock(return_value=connection)
    monkeypatch.setattr(psycopg, "connect", connect)
    connector = DirectPostgresqlConnector(FixedClock(NOW), max_connect_seconds=5)

    result = connector.test_connection(
        _configuration(),
        ResolvedPostgresqlCredential("crm_reader", "runtime-value"),
        _scope(),
        deadline_at=NOW + timedelta(seconds=30),
    )

    assert result.database_name == "crm_dev"
    assert result.server_version == "17.11"
    assert result.tested_at == NOW
    assert connect.call_args.kwargs["dbname"] == "crm_dev"
    assert connect.call_args.kwargs["host"] == "crm-db"
    executed_sql = " ".join(str(call.args[0]) for call in connection.execute.call_args_list)
    assert "current_database" in executed_sql
    assert "has_schema_privilege" in executed_sql
    assert all(word not in executed_sql.upper() for word in ("INSERT ", "UPDATE ", "DELETE "))


@pytest.mark.integration
@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (psycopg.errors.InvalidPassword("invalid"), SourceAuthenticationError),
        (psycopg.errors.InsufficientPrivilege("denied"), SourcePermissionError),
        (psycopg.errors.InvalidCatalogName("missing"), ConfigurationError),
        (psycopg.OperationalError("offline"), DependencyUnavailableError),
    ],
)
def test_psycopg_failures_map_to_safe_stable_errors(
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    expected: type[Exception],
) -> None:
    def fail(**_: Any) -> None:
        raise error

    monkeypatch.setattr(psycopg, "connect", fail)
    connector = DirectPostgresqlConnector(FixedClock(NOW), max_connect_seconds=5)

    with pytest.raises(expected) as caught:
        connector.test_connection(
            _configuration(),
            ResolvedPostgresqlCredential("crm_reader", "runtime-value"),
            _scope(),
            deadline_at=NOW + timedelta(seconds=30),
        )
    assert "invalid" not in str(caught.value).lower()
    assert "denied" not in str(caught.value).lower()
    assert "offline" not in str(caught.value).lower()


@pytest.mark.integration
def test_database_identity_and_scope_permission_must_match_configuration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connector = DirectPostgresqlConnector(FixedClock(NOW), max_connect_seconds=5)

    monkeypatch.setattr(psycopg, "connect", MagicMock(return_value=_connection("other")))
    with pytest.raises(ConfigurationError):
        connector.test_connection(
            _configuration(),
            ResolvedPostgresqlCredential("crm_reader", "runtime-value"),
            _scope(),
            deadline_at=NOW + timedelta(seconds=30),
        )

    monkeypatch.setattr(psycopg, "connect", MagicMock(return_value=_connection(permitted=False)))
    with pytest.raises(SourcePermissionError):
        connector.test_connection(
            _configuration(),
            ResolvedPostgresqlCredential("crm_reader", "runtime-value"),
            _scope(),
            deadline_at=NOW + timedelta(seconds=30),
        )
