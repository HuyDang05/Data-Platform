"""Fault injection proves discovery never exposes a partial snapshot."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.connector import PostgresqlConnector
from data_platform.layer1.application.ports.credentials import CredentialResolver
from data_platform.layer1.application.use_cases.execute_operation import ExecuteDiscovery
from data_platform.layer1.contracts.errors import MetadataCollectionError
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalAssetCandidate,
    DeclaredTypeIdentity,
    ExternalIdentity,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
)
from data_platform.layer1.domain.operation import OperationRun, OperationState, OperationType
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect, ScopeRule
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration, SslMode
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")


def _observation() -> TechnicalAssetObservation:
    return TechnicalAssetObservation(
        identity=ExternalIdentity("crm_dev", "public", "customer"),
        asset_type=AssetType.TABLE,
        object_comment=None,
        fields=(
            TechnicalFieldObservation(
                "id",
                1,
                "bigint",
                DeclaredTypeIdentity("pg_catalog", "int8", "N"),
                False,
                primary_key_ordinal=1,
            ),
        ),
        relationships=(),
    )


def _state() -> dict[str, Any]:
    configuration = SourceConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        host="crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by="test",
        created_at=NOW,
    )
    source = RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="CRM Demo",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
    )
    scope = DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE,)),),
        created_by="test",
        created_at=NOW,
    )
    run = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    ).start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    return {
        "source": source,
        "configuration": configuration,
        "scope": scope,
        "run": replace(run, execution_attempt_count=2),
        "assets": [],
        "versions": [],
    }


@dataclass
class _AtomicUnit:
    state: dict[str, Any]
    failure_point: str

    def get_source(self, tenant_id: str, source_id: UUID) -> RegisteredSource:
        return cast(RegisteredSource, self.state["source"])

    def get_configuration(
        self, tenant_id: str, source_id: UUID, version: int
    ) -> SourceConfiguration:
        return cast(SourceConfiguration, self.state["configuration"])

    def get_scope(self, tenant_id: str, source_id: UUID, version: int) -> DiscoveryScope:
        return cast(DiscoveryScope, self.state["scope"])

    def publish_initial_discovery(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        candidates: tuple[CanonicalAssetCandidate, ...],
        now: datetime,
    ) -> OperationRun:
        self.state["assets"].extend(candidate.asset_id for candidate in candidates)
        if self.failure_point == "asset_insert":
            raise RuntimeError("asset insert fault")
        self.state["versions"].extend(candidate.fingerprint for candidate in candidates)
        if self.failure_point == "version_insert":
            raise RuntimeError("version insert fault")
        source = cast(RegisteredSource, self.state["source"])
        self.state["source"] = source.with_discovery_result(run_id=run_id, now=now)
        if self.failure_point == "pointer_update":
            raise RuntimeError("pointer update fault")
        run = cast(OperationRun, self.state["run"]).succeed(
            {"asset_count": len(candidates)}, now=now
        )
        self.state["run"] = run
        return run

    def complete_discovery_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        *,
        execution_token: UUID,
        expected_row_version: int,
        code: str,
        message: str,
        retryable: bool,
        now: datetime,
    ) -> bool:
        run = cast(OperationRun, self.state["run"])
        self.state["run"] = run.fail(code=code, message=message, retryable=retryable, now=now)
        return True


class _AtomicRepository:
    def __init__(self, state: dict[str, Any], failure_point: str) -> None:
        self.state = state
        self.failure_point = failure_point

    @contextmanager
    def transaction(self) -> Iterator[_AtomicUnit]:
        staged = deepcopy(self.state)
        try:
            yield _AtomicUnit(staged, self.failure_point)
        except Exception:
            raise
        else:
            self.state.clear()
            self.state.update(staged)


@pytest.mark.integration
@pytest.mark.parametrize(
    "failure_point",
    ["collection", "normalization", "asset_insert", "version_insert", "pointer_update"],
)
def test_faults_leave_zero_partial_snapshot(failure_point: str) -> None:
    state = _state()
    repository = _AtomicRepository(state, failure_point)
    resolver = MagicMock()
    resolver.resolve.return_value = object()
    connector = MagicMock()
    if failure_point == "collection":
        connector.collect_metadata.side_effect = MetadataCollectionError("catalog unavailable")
    elif failure_point == "normalization":
        connector.collect_metadata.return_value = (_observation(), _observation())
    else:
        connector.collect_metadata.return_value = (_observation(),)
    executor = ExecuteDiscovery(
        cast(CatalogRepository, repository),
        cast(CredentialResolver, resolver),
        cast(PostgresqlConnector, connector),
        FixedClock(NOW + timedelta(seconds=2)),
    )

    outcome = executor.execute(cast(OperationRun, state["run"]), execution_token=RUN_ID)

    assert outcome.status == "failed"
    assert state["assets"] == [] and state["versions"] == []
    assert cast(RegisteredSource, state["source"]).latest_discovery_run_id is None
    assert cast(OperationRun, state["run"]).state is OperationState.FAILED
