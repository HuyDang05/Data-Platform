"""US5 PostgreSQL catalog adapter tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock
from uuid import UUID

import psycopg
import pytest

from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.domain.metadata import AssetType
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
        rules=(
            ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE, ObjectType.VIEW)),
            ScopeRule(ScopeEffect.DENY, "public", "audit_log", (ObjectType.TABLE,)),
        ),
        created_by="local-developer",
        created_at=NOW,
    )


@pytest.mark.integration
def test_catalog_uses_one_read_only_snapshot_and_scopes_before_detail_queries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    inventory = [
        (11, "public", "Order.Item", "r", "Synthetic", True, True),
        (12, "public", "audit_log", "r", None, True, True),
    ]
    fields = [
        (11, "OrderID", 1, "bigint", "pg_catalog", "int8", "N", True, None, None),
        (11, "Tenant", 2, "text", "pg_catalog", "text", "S", True, None, None),
        (11, "audit_id", 3, "bigint", "pg_catalog", "int8", "N", False, None, None),
    ]
    constraints = [
        (11, "p", 101, 1, "OrderID", None, None, None),
        (11, "p", 101, 2, "Tenant", None, None, None),
        (11, "f", 102, 1, "audit_id", "public", "audit_log", "id"),
    ]
    connection.execute.side_effect = [
        MagicMock(),
        MagicMock(fetchall=MagicMock(return_value=inventory)),
        MagicMock(fetchall=MagicMock(return_value=fields)),
        MagicMock(fetchall=MagicMock(return_value=constraints)),
    ]
    monkeypatch.setattr(psycopg, "connect", MagicMock(return_value=connection))

    observations = DirectPostgresqlConnector(FixedClock(NOW)).collect_metadata(
        _configuration(),
        ResolvedPostgresqlCredential("crm_reader", "runtime-value"),
        _scope(),
        deadline_at=NOW + timedelta(seconds=120),
    )

    assert len(observations) == 1
    observed = observations[0]
    assert observed.identity.object_name == "Order.Item"
    assert observed.asset_type is AssetType.TABLE
    assert [field.primary_key_ordinal for field in observed.fields] == [1, 2, None]
    assert observed.relationships[0].source_columns == ("audit_id",)
    assert observed.relationships[0].target.object_name == "audit_log"
    calls = connection.execute.call_args_list
    assert "REPEATABLE READ, READ ONLY" in calls[0].args[0]
    assert calls[2].args[1] == ([11],)
    assert calls[3].args[1] == ([11],)
    catalog_sql = " ".join(str(call.args[0]) for call in calls[1:]).upper()
    assert all(keyword not in catalog_sql for keyword in ("INSERT ", "UPDATE ", "DELETE "))


@pytest.mark.integration
def test_allowed_relation_without_privilege_fails_instead_of_publishing_partial_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from data_platform.layer1.contracts.errors import SourcePermissionError

    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.side_effect = [
        MagicMock(),
        MagicMock(
            fetchall=MagicMock(return_value=[(11, "public", "customer", "r", None, True, False)])
        ),
    ]
    monkeypatch.setattr(psycopg, "connect", MagicMock(return_value=connection))

    with pytest.raises(SourcePermissionError):
        DirectPostgresqlConnector(FixedClock(NOW)).collect_metadata(
            _configuration(),
            ResolvedPostgresqlCredential("crm_reader", "runtime-value"),
            _scope(),
            deadline_at=NOW + timedelta(seconds=120),
        )
