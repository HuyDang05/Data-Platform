"""Closed F001 contracts and safe error vocabulary tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID

import pytest
from pydantic import ValidationError

from data_platform.layer1.application.ports.audit import Layer1AuditFact
from data_platform.layer1.application.ports.connector import ConnectionTestObservation
from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.contracts.assets import (
    AssetDetail,
    AssetRelationship,
    AssetSummary,
    DeclaredTypeIdentity,
    ExternalIdentity,
    MetadataDiff,
    MetadataVersion,
    SchemaField,
)
from data_platform.layer1.contracts.errors import (
    ConfigurationError,
    ConflictError,
    DependencyUnavailableError,
    InternalLayer1Error,
    Layer1ErrorCode,
    MetadataCollectionError,
    ResourceNotFoundError,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.contracts.operations import (
    ConnectionTestResult,
    DiscoveryResult,
    Layer1OperationTaskV1,
    OperationFailure,
    OperationRun,
)
from data_platform.layer1.contracts.sources import (
    DiscoveryScopeInput,
    DiscoveryScopeView,
    ScopeRuleContract,
    SourceConfigurationView,
    SourceCreate,
    SourceDetail,
    SourceSummary,
)

NOW = datetime(2026, 9, 14, 8, 0, tzinfo=UTC)
RUN_ID = UUID("22222222-2222-4222-8222-222222222222")
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
ASSET_ID = UUID("44444444-4444-4444-8444-444444444444")
VERSION_ID = UUID("55555555-5555-4555-8555-555555555555")
CORRELATION_ID = UUID("33333333-3333-4333-8333-333333333333")


def _source_registration() -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "producer": "contract-test",
        "name": "CRM Demo",
        "description": "Synthetic CRM source",
        "configuration": {
            "schema_version": "1.0",
            "producer": "contract-test",
            "host": "crm-db",
            "port": 5432,
            "database_name": "crm_dev",
            "credential_ref": "local://crm-demo",
            "ssl_mode": "disable",
        },
        "scope": {
            "schema_version": "1.0",
            "producer": "contract-test",
            "rules": [
                {
                    "effect": "ALLOW",
                    "schema_pattern": "public",
                    "object_pattern": "*",
                    "object_types": ["TABLE", "VIEW"],
                }
            ],
        },
    }


def _operation_message(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "schema_version": "1.0",
        "producer": "data-platform-api",
        "operation": "discovery",
        "run_id": RUN_ID,
        "source_id": SOURCE_ID,
        "configuration_version": 1,
        "scope_version": 1,
        "environment_id": "f001-test",
        "tenant_id": "synthetic-tenant",
        "correlation_id": CORRELATION_ID,
        "idempotency_key": "discovery:0001",
        "request_checksum": "a" * 64,
        "published_at": NOW,
        "deadline_at": NOW + timedelta(seconds=120),
    }
    value.update(overrides)
    return value


def _source_summary() -> SourceSummary:
    return SourceSummary(
        source_id=SOURCE_ID,
        name="CRM Demo",
        source_type="POSTGRESQL",
        lifecycle="DRAFT",
        health="UNKNOWN",
        configuration_version=1,
        scope_version=1,
        created_at=NOW,
        updated_at=NOW,
    )


def _metadata_version() -> MetadataVersion:
    return MetadataVersion(
        version_id=VERSION_ID,
        version_number=1,
        fingerprint="b" * 64,
        creating_run_id=RUN_ID,
        observed_at=NOW,
        object_comment="Customers",
        fields=(
            SchemaField(
                name="id",
                ordinal_position=1,
                source_datatype="int8",
                declared_type_identity=DeclaredTypeIdentity(
                    schema_name="pg_catalog", type_name="int8", category="N"
                ),
                canonical_datatype="INTEGER",
                nullable=False,
                primary_key_ordinal=1,
            ),
        ),
        relationships=(),
        diff=(MetadataDiff(change_type="FIELD_ADDED", subject="id", before=None, after={}),),
    )


@pytest.mark.unit
def test_source_registration_contract_is_closed_and_preserves_required_port() -> None:
    request = SourceCreate.model_validate(_source_registration())

    assert request.configuration.port == 5432
    assert request.scope.rules[0].object_types == ("TABLE", "VIEW")
    assert "port" in request.configuration.model_json_schema()["required"]
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        SourceCreate.model_validate({**_source_registration(), "password": "not-allowed"})


@pytest.mark.unit
def test_scope_contract_requires_unique_types_and_at_least_one_allow() -> None:
    with pytest.raises(ValidationError, match="object_types must be unique"):
        ScopeRuleContract(
            effect="ALLOW",
            schema_pattern="public",
            object_pattern="*",
            object_types=("TABLE", "TABLE"),
        )
    deny = ScopeRuleContract(
        effect="DENY",
        schema_pattern="public",
        object_pattern="audit_*",
        object_types=("TABLE",),
    )
    with pytest.raises(ValidationError, match="at least one ALLOW"):
        DiscoveryScopeInput(schema_version="1.0", producer="contract-test", rules=(deny,))


@pytest.mark.unit
def test_source_read_contracts_normalize_timestamps_and_exclude_secrets() -> None:
    offset_time = NOW.astimezone(timezone(timedelta(hours=7)))
    summary = _source_summary().model_copy(update={"updated_at": offset_time})
    detail = SourceDetail(
        source=summary,
        description="Synthetic source",
        configuration=SourceConfigurationView(
            version=1,
            host="crm-db",
            port=5432,
            database_name="crm_dev",
            credential_ref="local://crm-demo",
            ssl_mode="disable",
        ),
        scope=DiscoveryScopeView(
            version=1,
            fingerprint="a" * 64,
            rules=(
                ScopeRuleContract(
                    effect="ALLOW",
                    schema_pattern="public",
                    object_pattern="*",
                    object_types=("TABLE",),
                ),
            ),
        ),
    )

    assert detail.source.updated_at.utcoffset() == timedelta(hours=7)
    assert "password" not in detail.model_dump_json()
    with pytest.raises(ValidationError, match="timezone-aware"):
        SourceSummary(**{**_source_summary().model_dump(), "created_at": datetime(2026, 9, 14)})


@pytest.mark.unit
def test_worker_message_pins_versions_and_requires_strict_utc_deadline() -> None:
    discovery = Layer1OperationTaskV1.model_validate(_operation_message())
    connection = Layer1OperationTaskV1.model_validate(
        _operation_message(operation="connection_test", scope_version=None)
    )

    assert discovery.scope_version == 1
    assert connection.scope_version is None
    with pytest.raises(ValidationError, match="requires scope_version"):
        Layer1OperationTaskV1.model_validate(_operation_message(scope_version=None))
    with pytest.raises(ValidationError, match="requires null scope_version"):
        Layer1OperationTaskV1.model_validate(_operation_message(operation="connection_test"))
    with pytest.raises(ValidationError, match="must follow"):
        Layer1OperationTaskV1.model_validate(_operation_message(deadline_at=NOW))
    with pytest.raises(ValidationError, match="timezone-aware UTC"):
        Layer1OperationTaskV1.model_validate(
            _operation_message(published_at=NOW.astimezone(timezone(timedelta(hours=7))))
        )


@pytest.mark.unit
def test_operation_response_enforces_state_specific_result_or_safe_error() -> None:
    result = ConnectionTestResult(
        connected=True,
        database_name="crm_dev",
        tested_at=NOW.astimezone(timezone(timedelta(hours=7))),
    )
    succeeded = OperationRun(
        run_id=RUN_ID,
        source_id=SOURCE_ID,
        operation="connection_test",
        state="succeeded",
        configuration_version=1,
        scope_version=None,
        correlation_id=CORRELATION_ID,
        attempts=1,
        created_at=NOW,
        started_at=NOW,
        completed_at=NOW + timedelta(seconds=1),
        result=result,
        error=None,
    )
    failed = succeeded.model_copy(
        update={
            "state": "failed",
            "result": None,
            "error": OperationFailure(
                code="AUTH_ERROR", message="Source authentication failed", retryable=False
            ),
        }
    )

    assert result.server_version == "unknown"
    assert result.tested_at.tzinfo is UTC
    assert succeeded.result == result
    assert failed.error is not None and failed.error.code == "AUTH_ERROR"
    with pytest.raises(ValidationError, match="requires only a result"):
        OperationRun(**{**succeeded.model_dump(), "result": None})
    with pytest.raises(ValidationError, match="result type is invalid"):
        OperationRun(
            **{
                **succeeded.model_dump(),
                "result": DiscoveryResult(
                    asset_count=1,
                    changed_count=1,
                    unchanged_count=0,
                    not_observed_count=0,
                ),
            }
        )


@pytest.mark.unit
def test_asset_contract_enforces_relationship_resolution_and_utc_history() -> None:
    identity = ExternalIdentity(
        database_name="crm_dev", schema_name="public", object_name="customers"
    )
    relationship = AssetRelationship(
        source_columns=("account_id",),
        target=ExternalIdentity(
            database_name="crm_dev", schema_name="public", object_name="accounts"
        ),
        target_columns=("id",),
        resolution_status="RESOLVED",
        target_asset_id=UUID(int=8),
    )
    summary = AssetSummary(
        asset_id=ASSET_ID,
        source_id=SOURCE_ID,
        external_identity=identity,
        asset_type="TABLE",
        observation_status="ACTIVE",
        current_version=1,
        fingerprint="b" * 64,
        last_observed_run_id=RUN_ID,
    )
    detail = AssetDetail(
        asset=summary,
        first_seen_at=NOW,
        last_observed_at=NOW,
        metadata=_metadata_version().model_copy(update={"relationships": (relationship,)}),
    )

    assert detail.metadata.relationships[0].relationship_type == "FOREIGN_KEY"
    with pytest.raises(ValidationError, match="paired"):
        AssetRelationship(
            source_columns=("a", "b"),
            target=identity,
            target_columns=("id",),
            resolution_status="EXTERNAL",
        )
    with pytest.raises(ValidationError, match="requires target_asset_id"):
        AssetRelationship(
            source_columns=("id",),
            target=identity,
            target_columns=("id",),
            resolution_status="RESOLVED",
        )
    with pytest.raises(ValidationError, match="timezone-aware"):
        MetadataVersion(
            **{**_metadata_version().model_dump(), "observed_at": datetime(2026, 9, 14)}
        )


@pytest.mark.unit
def test_error_vocabulary_is_stable_safe_and_retryable_only_for_dependency_failure() -> None:
    errors = (
        ConfigurationError(details={"field": "host"}),
        SourceAuthenticationError(),
        SourcePermissionError(),
        ResourceNotFoundError(),
        ConflictError(details={"source": "existing"}),
        DependencyUnavailableError(),
        MetadataCollectionError(),
        InternalLayer1Error(),
    )

    assert {error.code for error in errors} == {code.value for code in Layer1ErrorCode}
    assert [error.retryable for error in errors].count(True) == 1
    assert errors[0].details == {"field": "host"}


@pytest.mark.unit
def test_framework_free_port_values_do_not_expose_ephemeral_credentials() -> None:
    credential = ResolvedPostgresqlCredential(username="crm_reader", password="secret")  # noqa: S106
    observation = ConnectionTestObservation("crm_dev", "PostgreSQL 17", NOW)
    dispatch = DispatchOutcome(confirmed=True, attempts=1)
    audit = Layer1AuditFact("source.register", "source", SOURCE_ID, "accepted", None, NOW)

    assert "crm_reader" not in repr(credential)
    assert "secret" not in repr(credential)
    assert observation.database_name == "crm_dev"
    assert dispatch.confirmed
    assert audit.target_id == SOURCE_ID
