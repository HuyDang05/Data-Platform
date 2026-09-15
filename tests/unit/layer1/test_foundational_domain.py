"""Foundational business invariants shared by all F001 user stories."""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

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
    TechnicalFieldObservation,
    TechnicalRelationshipObservation,
    stable_asset_id,
)
from data_platform.layer1.domain.operation import (
    DispatchState,
    OperationRequest,
    OperationRun,
    OperationState,
    OperationType,
    operation_request_fingerprint,
)
from data_platform.layer1.domain.scope import (
    DiscoveryScope,
    ObjectType,
    ScopeEffect,
    ScopeRule,
    scope_fingerprint,
)
from data_platform.layer1.domain.source import (
    RegisteredSource,
    SourceConfiguration,
    SourceHealth,
    SourceLifecycle,
    SslMode,
    logical_endpoint_fingerprint,
    normalize_host,
    normalize_source_name,
)
from data_platform.shared.contracts.access import AccessContext

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")
TOKEN_ID = UUID("44444444-4444-4444-8444-444444444444")


def _configuration(version: int = 1, *, source_id: UUID = SOURCE_ID) -> SourceConfiguration:
    return SourceConfiguration.create(
        tenant_id="synthetic-tenant",
        source_id=source_id,
        version_number=version,
        host=" CRM-DB.EXAMPLE. ",
        port=5432,
        database_name="crm_dev",
        credential_ref=" local://crm-demo ",
        ssl_mode=SslMode.REQUIRE,
        created_by="local-developer",
        created_at=NOW,
    )


def _source() -> RegisteredSource:
    configuration = _configuration()
    return RegisteredSource.register(
        tenant_id="synthetic-tenant",
        name="  Crm Demo  ",
        description="Synthetic CRM source",
        endpoint_fingerprint=configuration.endpoint_fingerprint,
        created_at=NOW,
        source_id=SOURCE_ID,
    )


def _rules() -> tuple[ScopeRule, ...]:
    return (
        ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE, ObjectType.VIEW)),
        ScopeRule(ScopeEffect.DENY, "public", "audit_*", (ObjectType.TABLE,)),
    )


def _queued(operation_type: OperationType = OperationType.DISCOVERY) -> OperationRun:
    return OperationRun.queued(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        operation_type=operation_type,
        configuration_version=1,
        scope_version=1 if operation_type is OperationType.DISCOVERY else None,
        correlation_id=CORRELATION_ID,
        created_at=NOW,
        deadline_at=NOW + timedelta(seconds=120),
        run_id=RUN_ID,
    )


def _canonical_metadata() -> CanonicalMetadata:
    identity = ExternalIdentity("crm_dev", "public", "customers")
    field = SchemaField(
        name="id",
        ordinal_position=1,
        source_datatype="int8",
        declared_type_identity=DeclaredTypeIdentity("pg_catalog", "int8", "N"),
        canonical_datatype=CanonicalDataType.INTEGER,
        nullable=False,
        primary_key_ordinal=1,
    )
    relationship = AssetRelationship(
        source_columns=("account_id",),
        target=ExternalIdentity("crm_dev", "public", "accounts"),
        target_columns=("id",),
        resolution_status=ResolutionStatus.EXTERNAL,
    )
    return CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=identity,
        object_comment="Customers",
        fields=(field,),
        relationships=(relationship,),
    )


@pytest.mark.unit
def test_neutral_access_context_accepts_only_scoped_authorized_identity() -> None:
    context = AccessContext("f001-test", "synthetic-tenant", "local-developer", CORRELATION_ID)

    assert context.tenant_id == "synthetic-tenant"
    with pytest.raises(FrozenInstanceError):
        context.tenant_id = "another-tenant"  # type: ignore[misc]
    for invalid in ("ab", "UPPERCASE", "starts with space"):
        with pytest.raises(ValueError, match="scoped identifier"):
            AccessContext(invalid, "synthetic-tenant", "local-developer", CORRELATION_ID)


@pytest.mark.unit
def test_source_registration_normalizes_business_identity_and_starts_draft() -> None:
    configuration = _configuration()
    source = _source()

    assert normalize_host("CRM-DB.EXAMPLE.") == "crm-db.example"
    assert normalize_source_name("  Crm Demo  ") == ("Crm Demo", "crm demo")
    assert configuration.host == "crm-db.example"
    assert configuration.credential_ref == "local://crm-demo"
    assert configuration.endpoint_fingerprint == logical_endpoint_fingerprint(
        "crm-db.example", 5432, "crm_dev"
    )
    assert source.lifecycle is SourceLifecycle.DRAFT
    assert source.health is SourceHealth.UNKNOWN
    assert source.current_configuration_version == 1


@pytest.mark.unit
def test_configuration_change_resets_connection_gate_and_stale_completion_is_ignored() -> None:
    source = _source().with_connection_result(
        configuration_version=1,
        run_id=RUN_ID,
        succeeded=True,
        now=NOW + timedelta(seconds=1),
    )
    assert (source.lifecycle, source.health) == (SourceLifecycle.ACTIVE, SourceHealth.HEALTHY)

    changed = source.with_configuration(_configuration(2), now=NOW + timedelta(seconds=2))
    stale = changed.with_connection_result(
        configuration_version=1,
        run_id=TOKEN_ID,
        succeeded=False,
        now=NOW + timedelta(seconds=3),
    )
    failed = changed.with_connection_result(
        configuration_version=2,
        run_id=TOKEN_ID,
        succeeded=False,
        now=NOW + timedelta(seconds=4),
    )

    assert changed.lifecycle is SourceLifecycle.DRAFT
    assert changed.health is SourceHealth.UNKNOWN
    assert stale is changed
    assert failed.lifecycle is SourceLifecycle.DRAFT
    assert failed.health is SourceHealth.UNHEALTHY


@pytest.mark.unit
@pytest.mark.parametrize(
    ("factory", "message"),
    [
        (lambda: normalize_source_name(""), "source name"),
        (lambda: normalize_host("bad host"), "host is invalid"),
        (lambda: logical_endpoint_fingerprint("db", 0, "crm"), "port"),
        (lambda: logical_endpoint_fingerprint("db", 5432, ""), "database_name"),
        (lambda: replace(_configuration(), version_number=0), ""),
    ],
)
def test_source_value_factories_reject_invalid_input(factory: object, message: str) -> None:
    callable_factory = factory
    if message:
        with pytest.raises(ValueError, match=message):
            callable_factory()  # type: ignore[operator]
    else:
        # Frozen dataclasses allow persistence hydration, while the public factory owns validation.
        assert replace(_configuration(), version_number=0).version_number == 0


@pytest.mark.unit
def test_source_factories_reject_invalid_versions_ownership_and_timestamps() -> None:
    with pytest.raises(ValueError, match="version"):
        _configuration(0)
    with pytest.raises(ValueError, match="timezone-aware"):
        SourceConfiguration.create(
            tenant_id="synthetic-tenant",
            source_id=SOURCE_ID,
            version_number=1,
            host="db",
            port=5432,
            database_name="crm",
            credential_ref="local://crm-demo",
            ssl_mode=SslMode.DISABLE,
            created_by="actor",
            created_at=datetime(2026, 9, 14),
        )
    with pytest.raises(ValueError, match="belong"):
        _source().with_configuration(
            _configuration(2, source_id=UUID(int=9)), now=NOW + timedelta(seconds=1)
        )
    with pytest.raises(ValueError, match="next version"):
        _source().with_configuration(_configuration(3), now=NOW + timedelta(seconds=1))


@pytest.mark.unit
def test_scope_globs_are_case_sensitive_support_escaping_and_deny_wins() -> None:
    scope = DiscoveryScope.create(
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        version_number=1,
        rules=_rules(),
        created_by="local-developer",
        created_at=NOW,
    )
    escaped = ScopeRule(ScopeEffect.ALLOW, "public", r"literal\*name", (ObjectType.TABLE,))

    assert scope.includes("public", "customers", ObjectType.TABLE)
    assert scope.includes("public", "CustomerView", ObjectType.VIEW)
    assert not scope.includes("public", "audit_log", ObjectType.TABLE)
    assert not scope.includes("Public", "customers", ObjectType.TABLE)
    assert escaped.matches("public", "literal*name", ObjectType.TABLE)
    assert scope.fingerprint == scope_fingerprint(tuple(reversed(_rules())))


@pytest.mark.unit
def test_scope_rejects_open_or_invalid_rule_sets() -> None:
    with pytest.raises(ValueError, match="non-empty and unique"):
        ScopeRule(ScopeEffect.ALLOW, "public", "*", ())
    with pytest.raises(ValueError, match="non-empty and unique"):
        ScopeRule(ScopeEffect.ALLOW, "public", "*", (ObjectType.TABLE, ObjectType.TABLE))
    with pytest.raises(ValueError, match="allow rule"):
        DiscoveryScope.create(
            tenant_id="synthetic-tenant",
            source_id=SOURCE_ID,
            version_number=1,
            rules=(ScopeRule(ScopeEffect.DENY, "*", "*", (ObjectType.TABLE,)),),
            created_by="actor",
            created_at=NOW,
        )
    with pytest.raises(ValueError, match="positive"):
        DiscoveryScope.create(
            tenant_id="synthetic-tenant",
            source_id=SOURCE_ID,
            version_number=0,
            rules=_rules(),
            created_by="actor",
            created_at=NOW,
        )


@pytest.mark.unit
def test_operation_state_machine_pins_inputs_and_terminal_state_is_immutable() -> None:
    queued = _queued()
    running = queued.start(execution_token=TOKEN_ID, now=NOW + timedelta(seconds=1))
    succeeded = running.succeed({"asset_count": 2}, now=NOW + timedelta(seconds=2))

    assert queued.request_fingerprint == operation_request_fingerprint(
        OperationType.DISCOVERY, 1, 1
    )
    assert queued.dispatch_state is DispatchState.PENDING
    assert running.state is OperationState.RUNNING
    assert running.execution_attempt_count == 1
    assert succeeded.terminal
    assert succeeded.result_summary == {"asset_count": 2}
    with pytest.raises(ValueError, match="only a queued"):
        running.start(execution_token=TOKEN_ID, now=NOW)
    with pytest.raises(ValueError, match="immutable"):
        succeeded.fail(code="INTERNAL_ERROR", message="safe", retryable=False, now=NOW)


@pytest.mark.unit
def test_operation_failure_can_materialize_from_queue_and_request_is_closed() -> None:
    queued = _queued(OperationType.CONNECTION_TEST)
    failed = queued.fail(
        code="AUTH_ERROR",
        message="Source authentication failed",
        retryable=False,
        now=NOW + timedelta(seconds=1),
    )
    request = OperationRequest(
        tenant_id=queued.tenant_id,
        source_id=queued.source_id,
        operation_type=queued.operation_type,
        idempotency_key="connection:0001",
        request_fingerprint=queued.request_fingerprint,
        run_id=queued.id,
        created_at=NOW,
    )

    assert failed.state is OperationState.FAILED
    assert failed.error_code == "AUTH_ERROR"
    assert request.run_id == RUN_ID
    with pytest.raises(ValueError, match="idempotency key"):
        replace(request, idempotency_key="contains space")
    with pytest.raises(ValueError, match="SHA-256"):
        replace(request, request_fingerprint="A" * 64)


@pytest.mark.unit
def test_operation_run_rejects_unpinned_or_inconsistent_states() -> None:
    discovery = _queued()
    connection = _queued(OperationType.CONNECTION_TEST)

    with pytest.raises(ValueError, match="scope version"):
        replace(discovery, scope_version=None)
    with pytest.raises(ValueError, match="must not pin"):
        replace(connection, scope_version=1)
    with pytest.raises(ValueError, match="deadline"):
        replace(discovery, deadline_at=NOW)
    with pytest.raises(ValueError, match="claim token"):
        replace(discovery, state=OperationState.RUNNING)
    with pytest.raises(ValueError, match="only a running"):
        discovery.succeed({}, now=NOW)


@pytest.mark.unit
def test_metadata_identity_is_stable_and_does_not_include_asset_type() -> None:
    identity = ExternalIdentity("crm_dev", "public", "customers")

    first = stable_asset_id("synthetic-tenant", SOURCE_ID, identity)
    second = stable_asset_id("synthetic-tenant", SOURCE_ID, identity)

    assert first == second
    assert first.version == 5
    with pytest.raises(ValueError, match="must not be empty"):
        ExternalIdentity("", "public", "customers")


@pytest.mark.unit
def test_metadata_relationships_enforce_pairing_and_resolution() -> None:
    target = ExternalIdentity("crm_dev", "public", "accounts")

    resolved = AssetRelationship(
        source_columns=("account_id",),
        target=target,
        target_columns=("id",),
        resolution_status=ResolutionStatus.RESOLVED,
        target_asset_id=UUID(int=8),
    )
    observation = TechnicalRelationshipObservation(("account_id",), target, ("id",))

    assert resolved.target_asset_id == UUID(int=8)
    assert observation.target_columns == ("id",)
    with pytest.raises(ValueError, match="paired"):
        TechnicalRelationshipObservation((), target, ())
    with pytest.raises(ValueError, match="target asset identity"):
        replace(resolved, target_asset_id=None)
    with pytest.raises(ValueError, match="must not claim"):
        AssetRelationship(("account_id",), target, ("id",), ResolutionStatus.EXTERNAL, UUID(int=8))


@pytest.mark.unit
def test_metadata_asset_and_version_validate_canonical_provenance() -> None:
    metadata = _canonical_metadata()
    asset_id = stable_asset_id("synthetic-tenant", SOURCE_ID, metadata.identity)
    version_id = UUID("55555555-5555-4555-8555-555555555555")
    diff = MetadataDiff(ChangeType.FIELD_ADDED, "email", None, {"type": "STRING"})
    version = MetadataVersion(
        id=version_id,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        asset_id=asset_id,
        version_number=1,
        fingerprint="b" * 64,
        predecessor_version_id=None,
        creating_run_id=RUN_ID,
        canonical_metadata=metadata,
        structured_diff=(diff,),
        observed_at=NOW,
        created_at=NOW,
    )
    asset = DataAsset(
        id=asset_id,
        tenant_id="synthetic-tenant",
        source_id=SOURCE_ID,
        external_identity=metadata.identity,
        external_identity_fingerprint="a" * 64,
        display_name="customers",
        asset_type=AssetType.TABLE,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=version_id,
        current_version_number=1,
        current_fingerprint=version.fingerprint,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=RUN_ID,
        row_version=1,
    )

    assert asset.current_metadata_version_id == version.id
    assert isinstance(version.canonical_metadata, CanonicalMetadata)
    assert version.canonical_metadata.fields[0].canonical_datatype is CanonicalDataType.INTEGER
    with pytest.raises(ValueError, match="positive"):
        replace(version, version_number=0)
    with pytest.raises(ValueError, match="SHA-256"):
        replace(asset, current_fingerprint="invalid")
    with pytest.raises(ValueError, match="must not precede"):
        replace(asset, last_observed_at=NOW - timedelta(seconds=1))


@pytest.mark.unit
def test_metadata_field_observations_reject_invalid_ordinals() -> None:
    declared = DeclaredTypeIdentity("pg_catalog", "int8")
    with pytest.raises(ValueError, match="field ordinal"):
        TechnicalFieldObservation("id", 0, "int8", declared, False)
    with pytest.raises(ValueError, match="primary-key ordinal"):
        TechnicalFieldObservation("id", 1, "int8", declared, False, primary_key_ordinal=0)
    with pytest.raises(ValueError, match="must not be empty"):
        DeclaredTypeIdentity("", "int8")
