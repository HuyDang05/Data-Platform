"""Tenant-scoped SQL catalog transaction and mapper tests."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import cast
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from data_platform.layer1.contracts.errors import ConflictError
from data_platform.layer1.domain.metadata import (
    AssetRelationship,
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    ChangeType,
    DataAsset,
    DeclaredTypeIdentity,
    ExternalIdentity,
    MetadataDiff,
    MetadataVersion,
    ObservationStatus,
    ResolutionStatus,
    SchemaField,
    stable_asset_id,
)
from data_platform.layer1.domain.operation import (
    DispatchState,
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
)
from data_platform.layer1.domain.scope import (
    DiscoveryScope,
    ObjectType,
    ScopeEffect,
    ScopeRule,
)
from data_platform.layer1.domain.source import RegisteredSource, SourceConfiguration, SslMode
from data_platform.layer1.infrastructure.db import repository as mapping
from data_platform.layer1.infrastructure.db.repository import (
    SqlCatalogRepository,
    SqlCatalogUnitOfWork,
)

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")
VERSION_ID = UUID("55555555-5555-4555-8555-555555555555")


def _catalog_values() -> tuple[
    RegisteredSource,
    SourceConfiguration,
    DiscoveryScope,
    OperationRequest,
    OperationRun,
    DataAsset,
    MetadataVersion,
]:
    configuration = SourceConfiguration.create(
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
        rules=(ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE, ObjectType.VIEW)),),
        created_by="local-developer",
        created_at=NOW,
    )
    run = OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        configuration_version=1,
        scope_version=1,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )
    request = OperationRequest(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=OperationType.DISCOVERY,
        idempotency_key="discovery:0001",
        request_fingerprint=run.request_fingerprint,
        run_id=RUN_ID,
        created_at=NOW,
    )
    identity = ExternalIdentity("crm_dev", "public", "customers")
    asset_id = stable_asset_id("synthetic-tenant", SOURCE_ID, identity)
    relationship = AssetRelationship(
        source_columns=("account_id",),
        target=ExternalIdentity("crm_dev", "public", "accounts"),
        target_columns=("id",),
        resolution_status=ResolutionStatus.RESOLVED,
        target_asset_id=UUID(int=9),
    )
    canonical = CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=identity,
        object_comment="Customers",
        fields=(
            SchemaField(
                name="id",
                ordinal_position=1,
                source_datatype="int8",
                declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
                canonical_datatype=CanonicalDataType.INTEGER,
                nullable=False,
                safe_default_expression=None,
                comment="Identifier",
                primary_key_ordinal=1,
            ),
        ),
        relationships=(relationship,),
    )
    version = MetadataVersion(
        id=VERSION_ID,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        asset_id=asset_id,
        version_number=1,
        fingerprint="b" * 64,
        predecessor_version_id=None,
        creating_run_id=RUN_ID,
        canonical_metadata=canonical,
        structured_diff=(MetadataDiff(ChangeType.FIELD_ADDED, "id", None, {"type": "INTEGER"}),),
        observed_at=NOW,
        created_at=NOW,
    )
    asset = DataAsset(
        id=asset_id,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        external_identity=identity,
        external_identity_fingerprint="a" * 64,
        display_name="customers",
        asset_type=AssetType.TABLE,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=VERSION_ID,
        current_version_number=1,
        current_fingerprint="b" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        row_version=1,
    )
    return source, configuration, scope, request, run, asset, version


@pytest.mark.unit
def test_all_catalog_domain_models_round_trip_through_sqlalchemy_mappers() -> None:
    source, configuration, scope, _request, run, asset, version = _catalog_values()

    assert mapping._source_from_model(mapping._source_model(source)) == source
    assert (
        mapping._configuration_from_model(mapping._configuration_model(configuration))
        == configuration
    )
    assert mapping._scope_from_model(mapping._scope_model(scope)) == scope
    assert mapping._run_from_model(mapping._run_model(run)) == run
    assert mapping._asset_from_model(mapping._asset_model(asset)) == asset
    assert mapping._metadata_from_model(mapping._metadata_model(version)) == version


@pytest.mark.unit
def test_unit_of_work_adds_atomic_aggregate_pairs_to_one_session() -> None:
    source, configuration, scope, request, run, asset, version = _catalog_values()
    session = MagicMock()
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    unit.add_registration(source, configuration, scope)
    unit.add_operation(request, run)
    unit.add_asset_version(asset, version)

    assert session.add.call_count == 5
    assert session.add.call_args_list[0].args[0].id == source.id
    assert session.add.call_args_list[1].args[0].id == run.id
    assert session.add.call_args_list[2].args[0].idempotency_key == "discovery:0001"
    assert session.add.call_args_list[3].args[0].id == asset.id
    assert session.add.call_args_list[4].args[0].id == version.id
    assert session.flush.call_count == 3
    assert session.add_all.call_count == 1
    assert len(session.add_all.call_args_list[0].args[0]) == 2


@pytest.mark.unit
def test_unit_of_work_reads_are_tenant_scoped_and_map_rows() -> None:
    source, configuration, scope, _request, run, asset, version = _catalog_values()
    session = MagicMock()
    unit = SqlCatalogUnitOfWork(cast(Session, session))
    source_row = mapping._source_model(source)
    configuration_row = mapping._configuration_model(configuration)
    scope_row = mapping._scope_model(scope)
    run_row = mapping._run_model(run)
    asset_row = mapping._asset_model(asset)
    version_row = mapping._metadata_model(version)

    session.scalar.side_effect = [
        source_row,
        source_row,
        configuration_row,
        scope_row,
        run_row,
        run_row,
        asset_row,
        None,
    ]
    assert unit.get_source("synthetic-tenant", SOURCE_ID) == source
    assert unit.lock_source("synthetic-tenant", SOURCE_ID) == source
    assert unit.get_configuration("synthetic-tenant", SOURCE_ID, 1) == configuration
    assert unit.get_scope("synthetic-tenant", SOURCE_ID, 1) == scope
    assert unit.get_operation("synthetic-tenant", RUN_ID) == run
    assert unit.find_active_operation("synthetic-tenant", SOURCE_ID, OperationType.DISCOVERY) == run
    assert unit.get_asset("synthetic-tenant", asset.id) == asset
    assert unit.get_source("other-tenant", SOURCE_ID) is None

    session.scalars.side_effect = [
        [source_row],
        [asset_row],
        [asset_row],
        [version_row],
    ]
    assert unit.list_sources("synthetic-tenant") == (source,)
    assert unit.list_assets("synthetic-tenant") == (asset,)
    assert unit.list_assets("synthetic-tenant", SOURCE_ID) == (asset,)
    assert unit.list_versions("synthetic-tenant", asset.id) == (version,)


@pytest.mark.unit
def test_repository_transaction_commits_or_rolls_back_and_always_closes() -> None:
    committed_session = MagicMock()
    committed_factory = MagicMock(return_value=committed_session)
    committed = SqlCatalogRepository(cast(sessionmaker[Session], committed_factory))

    with committed.transaction() as unit:
        assert unit.session is committed_session

    committed_session.commit.assert_called_once_with()
    committed_session.rollback.assert_not_called()
    committed_session.close.assert_called_once_with()

    failed_session = MagicMock()
    failed_factory = MagicMock(return_value=failed_session)
    failed = SqlCatalogRepository(cast(sessionmaker[Session], failed_factory))
    with pytest.raises(RuntimeError, match="abort"), failed.transaction():
        raise RuntimeError("abort")

    failed_session.commit.assert_not_called()
    failed_session.rollback.assert_called_once_with()
    failed_session.close.assert_called_once_with()


@pytest.mark.unit
def test_repository_duplicate_lookup_and_commit_race_are_safe_conflicts() -> None:
    source, _configuration, _scope, _request, _run, _asset, _version = _catalog_values()
    session = MagicMock()
    session.scalar.side_effect = [mapping._source_model(source), mapping._source_model(source)]
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    assert unit.find_source_by_name(source.tenant_id, source.normalized_name) == source
    assert (
        unit.find_source_by_endpoint(source.tenant_id, source.logical_endpoint_fingerprint)
        == source
    )

    session.commit.side_effect = IntegrityError("insert", {}, RuntimeError("unique"))
    factory = MagicMock(return_value=session)
    repository = SqlCatalogRepository(cast(sessionmaker[Session], factory))
    with pytest.raises(ConflictError), repository.transaction():
        pass
    session.rollback.assert_called_once_with()


@pytest.mark.unit
def test_operation_request_dispatch_and_claim_are_persisted_with_row_locking() -> None:
    source, _configuration, _scope, _request, _run, _asset, _version = _catalog_values()
    run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    )
    request = OperationRequest(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=run.operation_type,
        idempotency_key="connection:0001",
        request_fingerprint=run.request_fingerprint,
        run_id=run.id,
        created_at=NOW,
    )
    request_row = mapping._request_model(request)
    run_row = mapping._run_model(run)
    session = MagicMock()
    session.scalar.side_effect = [request_row, run_row, run_row]
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    unit.add_operation_request(request)
    assert (
        unit.get_operation_request(
            source.tenant_id, source.id, OperationType.CONNECTION_TEST, request.idempotency_key
        )
        == request
    )
    dispatched = unit.record_dispatch(source.tenant_id, run.id, confirmed=True, attempts=1, now=NOW)
    claim = unit.claim_operation(
        source.tenant_id,
        run.id,
        source_id=source.id,
        operation_type=OperationType.CONNECTION_TEST,
        request_fingerprint=run.request_fingerprint,
        execution_token=run.id,
        now=NOW + timedelta(seconds=1),
        max_attempts=2,
    )

    assert dispatched.dispatch_state is DispatchState.PUBLISHED
    assert claim.outcome == "claimed" and claim.run is not None
    assert claim.run.state is OperationState.RUNNING
    assert run_row.execution_attempt_count == 1
    session.add.assert_called_once()


@pytest.mark.unit
def test_dispatch_ack_does_not_invalidate_an_active_worker_claim() -> None:
    source, _configuration, _scope, _request, run, _asset, _version = _catalog_values()
    running = run.start(execution_token=run.id, now=NOW + timedelta(seconds=1))
    run_row = mapping._run_model(running)
    session = MagicMock()
    session.scalar.return_value = run_row
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    dispatched = unit.record_dispatch(
        source.tenant_id,
        running.id,
        confirmed=True,
        attempts=1,
        now=NOW + timedelta(seconds=2),
    )

    assert dispatched.dispatch_state is DispatchState.PUBLISHED
    assert dispatched.dispatch_attempt_count == 1
    assert dispatched.state is OperationState.RUNNING
    assert dispatched.execution_token == running.execution_token
    assert dispatched.row_version == running.row_version
    assert run_row.row_version == running.row_version


@pytest.mark.unit
def test_scope_version_persistence_advances_pointer_and_inserts_immutable_row() -> None:
    source, _configuration, scope, _request, _run, _asset, _version = _catalog_values()
    next_scope = DiscoveryScope.create(
        tenant_id=source.tenant_id,
        source_id=source.id,
        version_number=2,
        rules=(
            ScopeRule(
                ScopeEffect.ALLOW,
                "public",
                "customer*",
                (ObjectType.TABLE, ObjectType.VIEW),
            ),
        ),
        created_by="local-developer",
        created_at=NOW + timedelta(seconds=1),
    )
    updated = source.with_scope(next_scope, now=NOW + timedelta(seconds=1))
    source_row = mapping._source_model(source)
    session = MagicMock()
    session.scalar.return_value = source_row
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    unit.add_scope(updated, next_scope)

    assert source_row.current_scope_version == 2
    assert source_row.current_configuration_version == 1
    inserted = session.add.call_args.args[0]
    assert mapping._scope_from_model(inserted) == next_scope
    assert mapping._scope_from_model(mapping._scope_model(scope)) == scope


@pytest.mark.unit
def test_connection_completion_is_cas_guarded_and_stale_safe() -> None:
    source, _configuration, _scope, _request, _run, _asset, _version = _catalog_values()
    run = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    ).start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    run_row = mapping._run_model(run)
    source_row = mapping._source_model(source)
    session = MagicMock()
    session.scalar.side_effect = [run_row, source_row]
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    completed = unit.complete_connection_success(
        source.tenant_id,
        run.id,
        execution_token=RUN_ID,
        expected_row_version=run.row_version,
        result={
            "connected": True,
            "database_name": "crm_dev",
            "server_version": "17.6",
            "tested_at": NOW.isoformat(),
        },
        now=NOW + timedelta(seconds=2),
    )

    assert completed
    assert run_row.state == "succeeded"
    assert source_row.lifecycle == "ACTIVE" and source_row.health == "HEALTHY"
    assert source_row.latest_connection_run_id == run.id

    next_configuration = SourceConfiguration.create(
        tenant_id=source.tenant_id,
        source_id=source.id,
        version_number=2,
        host="new-crm-db",
        port=5432,
        database_name="crm_dev",
        credential_ref="local://crm-demo",
        ssl_mode=SslMode.DISABLE,
        created_by="local-developer",
        created_at=NOW,
    )
    stale_source = source.with_configuration(next_configuration, now=NOW)
    stale_source_row = mapping._source_model(stale_source)
    failed_run = replace(run, id=UUID(int=8), execution_token=UUID(int=8))
    failed_row = mapping._run_model(failed_run)
    session.scalar.side_effect = [failed_row, stale_source_row]
    assert unit.complete_connection_failure(
        stale_source.tenant_id,
        failed_run.id,
        execution_token=cast(UUID, failed_run.execution_token),
        expected_row_version=failed_run.row_version,
        code="AUTH_ERROR",
        message="Source authentication failed",
        retryable=False,
        now=NOW + timedelta(seconds=3),
    )
    assert failed_row.state == "failed"
    assert stale_source_row.lifecycle == "DRAFT"
    assert stale_source_row.health == "UNKNOWN"
    assert stale_source_row.latest_connection_run_id is None


@pytest.mark.unit
def test_operation_claim_handles_duplicate_expiry_and_cas_requeue() -> None:
    source, _configuration, _scope, _request, _run, _asset, _version = _catalog_values()
    queued = OperationRun.queued(
        tenant_id=source.tenant_id,
        source_id=source.id,
        operation_type=OperationType.CONNECTION_TEST,
        configuration_version=1,
        scope_version=None,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=30),
        run_id=RUN_ID,
    )
    running = queued.start(execution_token=RUN_ID, now=NOW + timedelta(seconds=1))
    running_row = mapping._run_model(running)
    expired_row = mapping._run_model(queued)
    session = MagicMock()
    session.scalar.side_effect = [running_row, running_row, running_row, expired_row]
    unit = SqlCatalogUnitOfWork(cast(Session, session))

    duplicate = unit.claim_operation(
        source.tenant_id,
        running.id,
        source_id=source.id,
        operation_type=OperationType.CONNECTION_TEST,
        request_fingerprint=running.request_fingerprint,
        execution_token=RUN_ID,
        now=NOW + timedelta(seconds=2),
        max_attempts=2,
    )
    assert duplicate.outcome == "duplicate"
    assert not unit.requeue_operation(
        source.tenant_id,
        running.id,
        execution_token=UUID(int=9),
        expected_row_version=running.row_version,
        now=NOW,
    )
    assert unit.requeue_operation(
        source.tenant_id,
        running.id,
        execution_token=RUN_ID,
        expected_row_version=running.row_version,
        now=NOW + timedelta(seconds=2),
    )
    assert running_row.state == "queued" and running_row.execution_token is None

    expired = unit.claim_operation(
        source.tenant_id,
        queued.id,
        source_id=source.id,
        operation_type=OperationType.CONNECTION_TEST,
        request_fingerprint=queued.request_fingerprint,
        execution_token=RUN_ID,
        now=queued.deadline_at,
        max_attempts=2,
    )
    assert expired.outcome == "expired"
    assert expired_row.state == "failed"
