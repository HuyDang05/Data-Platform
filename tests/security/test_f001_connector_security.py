"""Credential containment and read-only invariants for the F001 connector."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from celery import Celery
from pydantic import SecretStr

from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.application.ports.operation_publisher import OperationPublication
from data_platform.layer1.application.use_cases.queries import operation_run_contract
from data_platform.layer1.domain.operation import OperationRun, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import SourceConfiguration, SslMode
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.postgres.connector import DirectPostgresqlConnector
from data_platform.layer1.infrastructure.postgres.credentials import LocalCredentialResolver
from data_platform.layer1.infrastructure.queue.publisher import CeleryOperationPublisher
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
SECRET_CANARY = "canary-f001-runtime-secret"  # noqa: S105 - deliberate leak sentinel


class LocalSettings:
    crm_user = "crm_reader"

    @staticmethod
    def crm_password() -> SecretStr:
        return SecretStr(SECRET_CANARY)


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


def _run() -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
    )


@pytest.mark.security
def test_credential_is_resolved_only_at_runtime_and_hidden_from_repr() -> None:
    resolver = LocalCredentialResolver(LocalSettings())

    credential = resolver.resolve("local://crm-demo")

    assert credential.username == "crm_reader"
    assert credential.password == SECRET_CANARY
    assert SECRET_CANARY not in repr(credential)


@pytest.mark.security
def test_queue_database_and_public_result_contain_references_but_no_credential_or_dsn() -> None:
    celery = MagicMock()
    run = _run()
    publisher = CeleryOperationPublisher(cast(Celery, celery), FixedClock(NOW))

    publisher.publish(OperationPublication(run, "f001-test", "connection:safe"))

    message = celery.send_task.call_args.kwargs["args"][0]
    serialized_message = json.dumps(message)
    persisted = repr(mapping._run_model(run))
    public = operation_run_contract(run).model_dump_json()
    combined = "\n".join((serialized_message, persisted, public))
    assert run.request_fingerprint in serialized_message
    assert _configuration().credential_ref not in combined
    assert SECRET_CANARY not in combined
    assert "postgresql://" not in combined
    assert not ({"host", "password", "username", "credential_ref"} & set(message))


@pytest.mark.security
def test_connector_uses_runtime_secret_only_for_read_only_postgresql_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    connection = MagicMock()
    connection.__enter__.return_value = connection
    connection.execute.side_effect = [
        MagicMock(fetchone=MagicMock(return_value=("crm_dev", "17.6"))),
        MagicMock(fetchone=MagicMock(return_value=(True, True, True))),
    ]
    connect = MagicMock(return_value=connection)
    monkeypatch.setattr("psycopg.connect", connect)
    credential = ResolvedPostgresqlCredential("crm_reader", SECRET_CANARY)

    DirectPostgresqlConnector(FixedClock(NOW)).test_connection(
        _configuration(), credential, _scope(), deadline_at=NOW + timedelta(seconds=30)
    )

    kwargs = connect.call_args.kwargs
    assert kwargs["password"] == SECRET_CANARY
    assert kwargs["options"] == "-c default_transaction_read_only=on"
    statements = [str(call.args[0]).strip().upper() for call in connection.execute.call_args_list]
    assert statements and all(statement.startswith("SELECT") for statement in statements)
    assert all(
        token not in " ".join(statements)
        for token in ("INSERT ", "UPDATE ", "DELETE ", "ALTER ", "CREATE ", "DROP ")
    )
