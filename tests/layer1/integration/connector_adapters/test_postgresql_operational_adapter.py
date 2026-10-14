from __future__ import annotations

from pathlib import Path
from uuid import UUID

import psycopg
import pytest
from pydantic import ValidationError

from data_platform.layer1.connector_adapters.contracts.v1 import (
    AdapterPinV1,
    ConnectorOperationV1,
    ErrorCategory,
    PostgreSQLEndpointV1,
    TechnicalItemKind,
    ValidationOutcome,
)
from data_platform.layer1.connector_adapters.infrastructure.postgresql.composition import (
    build_operational_postgresql_adapter,
)
from data_platform.layer1.connector_adapters.infrastructure.postgresql.credentials import (
    FileCredentialResolver,
)
from data_platform.layer1.connector_adapters.infrastructure.postgresql.operational import (
    PostgreSQLAdapterOperationError,
    PostgreSQLOperationalAdapter,
)
from data_platform.layer1.validation_discovery.application.ports.connectors import ConnectorPort
from data_platform.layer1.validation_discovery.contracts.v1.discovery import BoundCursorV1

REFERENCE_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")
SOURCE_ID = UUID("bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb")
CONFIG_ID = UUID("cccccccc-cccc-cccc-cccc-cccccccccccc")
RUN_ID = UUID("dddddddd-dddd-dddd-dddd-dddddddddddd")
PIN = AdapterPinV1(key="postgresql", version="1.0.0", checksum="e" * 64)


def _operation(operation: str = "VALIDATE_CONNECTION") -> ConnectorOperationV1:
    return ConnectorOperationV1(
        operation=operation,
        organization_id="data-platform-foundation-dev",
        source_id=SOURCE_ID,
        config_version_id=CONFIG_ID,
        discovery_run_id=RUN_ID if operation == "DISCOVER_STRUCTURE" else None,
        operation_id=RUN_ID,
        adapter_pin=PIN,
        endpoint=PostgreSQLEndpointV1(
            host="db.example.test",
            port=5432,
            database="postgres",
            tls_mode="VERIFY_FULL",
        ),
        credential_ref_id=REFERENCE_ID,
        include_schemas=("public",),
        page_size=100,
        page_sequence=1,
    )


class _Result:
    def fetchone(self) -> tuple[str]:
        return ("postgres",)


class _Cursor:
    def __init__(self, rows: list[tuple[object, ...]]) -> None:
        self.rows = rows
        self.statement = ""
        self.parameters: object = None

    def execute(self, statement: str, parameters: object = None) -> None:
        self.statement = statement
        self.parameters = parameters

    def fetchmany(self, size: int) -> list[tuple[object, ...]]:
        return self.rows[:size]


class _Connection:
    def __init__(self, rows: list[tuple[object, ...]] | None = None) -> None:
        self.metadata_cursor = _Cursor(rows or [])
        self.statements: list[str] = []

    def __enter__(self) -> _Connection:
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def execute(self, statement: str) -> _Result:
        self.statements.append(statement)
        return _Result()

    def cursor(self) -> _Cursor:
        return self.metadata_cursor

    def rollback(self) -> None:
        return None


class _Credential:
    username = "postgres.ref"
    password = "not-logged"  # noqa: S105 - synthetic test credential


class _Resolver:
    def resolve(self, credential_ref_id: UUID) -> _Credential:
        assert credential_ref_id == REFERENCE_ID
        return _Credential()


def test_operation_contract_is_secret_free_and_discovery_has_run_identity() -> None:
    operation = _operation("DISCOVER_STRUCTURE")

    assert "password" not in operation.model_dump(mode="json")
    with pytest.raises(ValidationError):
        ConnectorOperationV1.model_validate(
            {**operation.model_dump(), "password": "must-not-cross-contract"}
        )
    with pytest.raises(ValidationError):
        ConnectorOperationV1.model_validate({**operation.model_dump(), "discovery_run_id": None})


def test_file_credential_resolver_resolves_only_the_configured_reference(tmp_path: Path) -> None:
    secret = tmp_path / "postgres-password"
    secret.write_text("secret-value\n", encoding="utf-8")
    resolver = FileCredentialResolver(
        reference_id=REFERENCE_ID,
        username="postgres.ref",
        password_file=secret,
    )

    credential = resolver.resolve(REFERENCE_ID)

    assert credential.username == "postgres.ref"
    assert credential.password == "secret-value"  # noqa: S105 - synthetic test credential
    assert "secret-value" not in repr(credential)
    with pytest.raises(LookupError, match="credential reference"):
        resolver.resolve(UUID(int=1))

    secret.unlink()
    with pytest.raises(LookupError, match="material"):
        resolver.resolve(REFERENCE_ID)
    secret.write_text("", encoding="utf-8")
    with pytest.raises(LookupError, match="material"):
        resolver.resolve(REFERENCE_ID)


def test_composition_builds_reference_resolving_operational_adapter(tmp_path: Path) -> None:
    password_file = tmp_path / "password"
    password_file.write_text("configured-value", encoding="utf-8")

    adapter = build_operational_postgresql_adapter(
        credential_ref_id=REFERENCE_ID,
        username="postgres.ref",
        password_file=password_file,
        connect=lambda **_: _Connection(),  # type: ignore[arg-type]
    )

    assert isinstance(adapter, ConnectorPort)
    assert adapter.validate(_operation()).outcome is ValidationOutcome.SUCCEEDED


def test_operational_adapter_satisfies_m03_port_and_validates_successfully() -> None:
    connection = _Connection()
    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=lambda **_: connection,  # type: ignore[arg-type]
    )

    assert isinstance(adapter, ConnectorPort)
    assert adapter.resolve_exact(PIN).adapter_key == "postgresql"
    result = adapter.validate(_operation())

    assert result.outcome is ValidationOutcome.SUCCEEDED
    assert result.error is None
    assert {fact.name for fact in result.facts} == {
        "authentication",
        "connection",
        "metadata_authorization",
        "protocol",
        "tls",
    }
    assert connection.statements == [
        "SET TRANSACTION READ ONLY",
        "SELECT current_database(), current_user, version()",
        "SELECT table_schema, table_name FROM information_schema.tables LIMIT 1",
    ]


def test_operational_adapter_supports_explicit_tls_require_mode() -> None:
    connection = _Connection()
    captured: dict[str, object] = {}

    def connect(**values: object) -> _Connection:
        captured.update(values)
        return connection

    operation = _operation().model_copy(
        update={
            "endpoint": PostgreSQLEndpointV1(
                host="db.example.test",
                port=5432,
                database="postgres",
                tls_mode="REQUIRE",
            )
        }
    )
    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=connect,  # type: ignore[arg-type]
    )

    assert adapter.validate(operation).outcome is ValidationOutcome.SUCCEEDED
    assert captured["sslmode"] == "require"


def test_validation_normalizes_an_unknown_credential_reference() -> None:
    class MissingResolver:
        def resolve(self, _: UUID) -> _Credential:
            raise LookupError("native credential detail")

    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=MissingResolver(),
        connect=lambda **_: _Connection(),  # type: ignore[arg-type]
    )

    result = adapter.validate(_operation())

    assert result.outcome is ValidationOutcome.FAILED
    assert result.error is not None
    assert result.error.category is ErrorCategory.CONFIG
    assert result.error.code == "L1-CREDENTIAL-UNAVAILABLE"
    assert "native" not in result.error.message


def test_exact_pin_and_operation_kind_are_enforced() -> None:
    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=lambda **_: _Connection(),  # type: ignore[arg-type]
    )
    wrong_pin = PIN.model_copy(update={"checksum": "f" * 64})

    with pytest.raises(LookupError, match="exact PostgreSQL adapter pin"):
        adapter.resolve_exact(wrong_pin)
    with pytest.raises(ValueError, match="VALIDATE_CONNECTION"):
        adapter.validate(_operation("DISCOVER_STRUCTURE"))
    adapter.close(str(RUN_ID))


@pytest.mark.parametrize(
    ("error", "category", "code", "retryable"),
    [
        (
            psycopg.errors.InvalidPassword("invalid password"),
            ErrorCategory.AUTHENTICATION,
            "L1-AUTH-FAILED",
            False,
        ),
        (
            psycopg.OperationalError("connection refused"),
            ErrorCategory.NETWORK,
            "L1-NETWORK-UNREACHABLE",
            True,
        ),
        (
            psycopg.errors.InsufficientPrivilege("permission denied"),
            ErrorCategory.AUTHORIZATION,
            "L1-METADATA-PERMISSION-DENIED",
            False,
        ),
        (
            psycopg.OperationalError("SSL certificate verify failed"),
            ErrorCategory.TLS,
            "L1-TLS-FAILED",
            False,
        ),
    ],
)
def test_validation_normalizes_provider_failures(
    error: Exception,
    category: ErrorCategory,
    code: str,
    retryable: bool,
) -> None:
    def fail(**_: object) -> _Connection:
        raise error

    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=fail,  # type: ignore[arg-type]
    )

    result = adapter.validate(_operation())

    assert result.outcome is ValidationOutcome.FAILED
    assert result.error is not None
    assert result.error.category is category
    assert result.error.code == code
    assert result.error.retryable is retryable
    assert "password" not in result.error.message.lower()
    assert "certificate" not in result.error.message.lower()


def test_discovery_returns_m03_page_with_relations_columns_constraints_and_indexes() -> None:
    rows = [
        (
            "RELATION",
            "public.orders",
            None,
            None,
            "TABLE",
            None,
            None,
            None,
            None,
            [],
            None,
            None,
            None,
            [],
        ),
        (
            "COLUMN",
            "public.orders.id",
            "public.orders",
            1,
            None,
            "uuid",
            False,
            "gen_random_uuid()",
            None,
            [],
            None,
            None,
            None,
            [],
        ),
        (
            "CONSTRAINT",
            "public.orders.orders_pkey",
            "public.orders",
            None,
            None,
            None,
            None,
            None,
            "PRIMARY_KEY",
            ["public.orders.id"],
            True,
            None,
            None,
            [],
        ),
        (
            "CONSTRAINT",
            "public.orders.orders_customer_fkey",
            "public.orders",
            None,
            None,
            None,
            None,
            None,
            "FOREIGN_KEY",
            ["public.orders.customer_id"],
            False,
            None,
            "public.customers",
            ["public.customers.id"],
        ),
        (
            "CONSTRAINT",
            "public.orders.orders_external_id_key",
            "public.orders",
            None,
            None,
            None,
            None,
            None,
            "UNIQUE",
            ["public.orders.external_id"],
            True,
            None,
            None,
            [],
        ),
        (
            "INDEX",
            "public.orders.orders_created_at_idx",
            "public.orders",
            None,
            None,
            None,
            None,
            None,
            None,
            ["public.orders.created_at"],
            False,
            "btree",
            None,
            [],
        ),
    ]
    connection = _Connection(rows)
    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=lambda **_: connection,  # type: ignore[arg-type]
    )

    page = adapter.discover(_operation("DISCOVER_STRUCTURE"))

    assert page.organization_id == "data-platform-foundation-dev"
    assert page.discovery_run_id == RUN_ID
    assert page.is_last_page
    assert {item.kind for item in page.items} == {
        TechnicalItemKind.RELATION,
        TechnicalItemKind.COLUMN,
        TechnicalItemKind.CONSTRAINT,
        TechnicalItemKind.INDEX,
    }
    column = next(item for item in page.items if item.kind == TechnicalItemKind.COLUMN)
    assert column.attributes.default_expression == "gen_random_uuid()"
    foreign_key = next(
        item for item in page.items if item.attributes.constraint_kind == "FOREIGN_KEY"
    )
    assert foreign_key.attributes.referenced_relation_identity == "public.customers"
    assert foreign_key.attributes.referenced_column_identities == ("public.customers.id",)
    assert "LIMIT %s OFFSET %s" in connection.metadata_cursor.statement
    assert connection.metadata_cursor.parameters == (["public"], 101, 0)


def test_discovery_issues_and_validates_a_bound_offset_cursor() -> None:
    rows = [
        (
            "RELATION",
            f"public.table_{index}",
            None,
            None,
            "TABLE",
            None,
            None,
            None,
            None,
            [],
            None,
            None,
            None,
            [],
        )
        for index in range(3)
    ]
    connection = _Connection(rows)
    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=lambda **_: connection,  # type: ignore[arg-type]
    )
    first_operation = _operation("DISCOVER_STRUCTURE").model_copy(update={"page_size": 2})

    first_page = adapter.discover(first_operation)

    assert not first_page.is_last_page
    assert first_page.next_cursor is not None
    assert first_page.next_cursor.opaque_value == "2"

    second_operation = first_operation.model_copy(
        update={"cursor": first_page.next_cursor, "page_sequence": 2}
    )
    adapter.discover(second_operation)
    assert connection.metadata_cursor.parameters == (["public"], 3, 2)

    invalid_cursor = BoundCursorV1(
        cursor_kind="postgresql-offset",
        opaque_value="2",
        binding_checksum="0" * 64,
    )
    with pytest.raises(ValueError, match="another operation"):
        adapter.discover(first_operation.model_copy(update={"cursor": invalid_cursor}))


def test_discovery_exposes_only_a_safe_normalized_provider_error() -> None:
    def fail(**_: object) -> _Connection:
        raise psycopg.errors.InsufficientPrivilege("native relation detail")

    adapter = PostgreSQLOperationalAdapter(
        credential_resolver=_Resolver(),
        connect=fail,  # type: ignore[arg-type]
    )

    with pytest.raises(PostgreSQLAdapterOperationError) as raised:
        adapter.discover(_operation("DISCOVER_STRUCTURE"))

    assert str(raised.value) == "L1-METADATA-PERMISSION-DENIED"
    assert raised.value.error.category is ErrorCategory.AUTHORIZATION
