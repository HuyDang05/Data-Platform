"""Operational PostgreSQL implementation of the public M02/M03 connector boundary."""

from __future__ import annotations

import hashlib
import json
import socket
from collections.abc import Callable
from typing import Any, cast

import psycopg

from data_platform.layer1.connector_adapters.contracts.v1 import (
    AdapterCapability,
    AdapterDescriptorV1,
    AdapterPinV1,
    AdapterStatus,
    Availability,
    ConnectorOperationV1,
    ErrorCategory,
    NormalizedAdapterErrorV1,
    SourceType,
    TechnicalValidationV1,
    ValidationFactV1,
    ValidationOperation,
    ValidationOutcome,
)
from data_platform.layer1.validation_discovery.contracts.v1.common import (
    AdapterPinV1 as M03AdapterPinV1,
)
from data_platform.layer1.validation_discovery.contracts.v1.discovery import (
    BoundCursorV1,
    CoverageDeltaV1,
    TechnicalDiscoveryPageV1,
    TechnicalItemV1,
)

from .credentials import CredentialResolver
from .validation_discovery import assert_metadata_only

VALIDATION_STATEMENTS = (
    "SET TRANSACTION READ ONLY",
    "SELECT current_database(), current_user, version()",
    "SELECT table_schema, table_name FROM information_schema.tables LIMIT 1",
)

DISCOVERY_QUERY = """
WITH requested_schemas AS (
    SELECT %s::text[] AS names
), metadata AS (
    SELECT
        CASE WHEN t.table_type = 'VIEW' THEN 'VIEW' ELSE 'RELATION' END AS kind,
        t.table_schema || '.' || t.table_name AS identity,
        NULL::text AS parent_identity,
        NULL::integer AS ordinal,
        t.table_type::text AS relation_kind,
        NULL::text AS native_type,
        NULL::boolean AS nullable,
        NULL::text AS default_expression,
        NULL::text AS constraint_kind,
        ARRAY[]::text[] AS column_identities,
        NULL::boolean AS is_unique,
        NULL::text AS index_kind,
        NULL::text AS referenced_relation_identity,
        ARRAY[]::text[] AS referenced_column_identities
    FROM information_schema.tables AS t
    CROSS JOIN requested_schemas AS scope
    WHERE t.table_schema::text = ANY(scope.names)

    UNION ALL

    SELECT
        'COLUMN',
        c.table_schema || '.' || c.table_name || '.' || c.column_name,
        c.table_schema || '.' || c.table_name,
        c.ordinal_position,
        NULL,
        c.data_type,
        c.is_nullable = 'YES',
        c.column_default,
        NULL,
        ARRAY[]::text[],
        NULL,
        NULL,
        NULL,
        ARRAY[]::text[]
    FROM information_schema.columns AS c
    CROSS JOIN requested_schemas AS scope
    WHERE c.table_schema::text = ANY(scope.names)

    UNION ALL

    SELECT
        'CONSTRAINT',
        n.nspname || '.' || rel.relname || '.' || con.conname,
        n.nspname || '.' || rel.relname,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        CASE con.contype
            WHEN 'p' THEN 'PRIMARY_KEY'
            WHEN 'f' THEN 'FOREIGN_KEY'
            WHEN 'u' THEN 'UNIQUE'
            WHEN 'c' THEN 'CHECK'
            ELSE 'OTHER'
        END,
        ARRAY(
            SELECT n.nspname || '.' || rel.relname || '.' || att.attname
            FROM unnest(con.conkey) WITH ORDINALITY AS key(attnum, position)
            JOIN pg_catalog.pg_attribute AS att
              ON att.attrelid = con.conrelid AND att.attnum = key.attnum
            ORDER BY key.position
        ),
        con.contype IN ('p', 'u'),
        NULL,
        CASE WHEN con.contype = 'f'
             THEN ref_n.nspname || '.' || ref_rel.relname
             ELSE NULL END,
        CASE WHEN con.contype = 'f' THEN ARRAY(
            SELECT ref_n.nspname || '.' || ref_rel.relname || '.' || ref_att.attname
            FROM unnest(con.confkey) WITH ORDINALITY AS key(attnum, position)
            JOIN pg_catalog.pg_attribute AS ref_att
              ON ref_att.attrelid = con.confrelid AND ref_att.attnum = key.attnum
            ORDER BY key.position
        ) ELSE ARRAY[]::text[] END
    FROM pg_catalog.pg_constraint AS con
    JOIN pg_catalog.pg_class AS rel ON rel.oid = con.conrelid
    JOIN pg_catalog.pg_namespace AS n ON n.oid = rel.relnamespace
    LEFT JOIN pg_catalog.pg_class AS ref_rel ON ref_rel.oid = con.confrelid
    LEFT JOIN pg_catalog.pg_namespace AS ref_n ON ref_n.oid = ref_rel.relnamespace
    CROSS JOIN requested_schemas AS scope
    WHERE n.nspname::text = ANY(scope.names)

    UNION ALL

    SELECT
        'INDEX',
        n.nspname || '.' || rel.relname || '.' || idx.relname,
        n.nspname || '.' || rel.relname,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        NULL,
        ARRAY(
            SELECT CASE
                WHEN key.attnum = 0 THEN pg_catalog.pg_get_indexdef(
                    ix.indexrelid, key.position::int, true
                )
                ELSE n.nspname || '.' || rel.relname || '.' || att.attname
            END
            FROM unnest(ix.indkey) WITH ORDINALITY AS key(attnum, position)
            LEFT JOIN pg_catalog.pg_attribute AS att
              ON att.attrelid = ix.indrelid AND att.attnum = key.attnum
            ORDER BY key.position
        ),
        ix.indisunique,
        access.amname,
        NULL,
        ARRAY[]::text[]
    FROM pg_catalog.pg_index AS ix
    JOIN pg_catalog.pg_class AS rel ON rel.oid = ix.indrelid
    JOIN pg_catalog.pg_namespace AS n ON n.oid = rel.relnamespace
    JOIN pg_catalog.pg_class AS idx ON idx.oid = ix.indexrelid
    JOIN pg_catalog.pg_am AS access ON access.oid = idx.relam
    CROSS JOIN requested_schemas AS scope
    WHERE n.nspname::text = ANY(scope.names)
)
SELECT
    kind, identity, parent_identity, ordinal, relation_kind, native_type, nullable,
    default_expression, constraint_kind, column_identities, is_unique, index_kind,
    referenced_relation_identity, referenced_column_identities
FROM metadata
ORDER BY identity, kind
LIMIT %s OFFSET %s
""".strip()


class PostgreSQLAdapterOperationError(RuntimeError):
    """Safe discovery failure carrying only a normalized adapter error."""

    def __init__(self, error: NormalizedAdapterErrorV1) -> None:
        super().__init__(error.code)
        self.error = error


class PostgreSQLOperationalAdapter:
    """Resolve credentials by reference and produce the exact reviewed M02/M03 DTOs."""

    def __init__(
        self,
        *,
        credential_resolver: CredentialResolver,
        connect: Callable[..., psycopg.Connection[Any]] = psycopg.connect,
        descriptor_version: str = "1.0.0",
        descriptor_checksum: str = "e" * 64,
    ) -> None:
        self._credentials = credential_resolver
        self._connect = connect
        self._descriptor = AdapterDescriptorV1(
            adapter_key="postgresql",
            adapter_version=descriptor_version,
            source_type=SourceType.POSTGRESQL,
            checksum=descriptor_checksum,
            status=AdapterStatus.ENABLED,
            capabilities=frozenset(
                {AdapterCapability.VALIDATE_CONNECTION, AdapterCapability.DISCOVER_STRUCTURE}
            ),
            supported_config_versions=frozenset({"1.0"}),
            supported_manifest_versions=frozenset({"1.0"}),
            supported_protocol_versions=frozenset({"postgresql"}),
            minimum_runtime_version="3.12",
        )

    def resolve_exact(self, adapter: AdapterPinV1) -> AdapterDescriptorV1:
        expected = (
            self._descriptor.adapter_key,
            self._descriptor.adapter_version,
            self._descriptor.checksum,
        )
        actual = (adapter.key, adapter.version, adapter.checksum)
        if actual != expected:
            raise LookupError("exact PostgreSQL adapter pin is unavailable")
        return self._descriptor

    def validate(self, operation: ConnectorOperationV1) -> TechnicalValidationV1:
        self._require_operation(operation, "VALIDATE_CONNECTION")
        try:
            connection_info = self._connection_info(operation)
            with self._connect(**connection_info, autocommit=False) as connection:
                connection.execute(VALIDATION_STATEMENTS[0])
                connection.execute(VALIDATION_STATEMENTS[1])
                connection.execute(VALIDATION_STATEMENTS[2])
                connection.rollback()
        except Exception as error:
            failure = _normalize_failure(
                error, operation="VALIDATE_CONNECTION", attempt=operation.attempt
            )
            return TechnicalValidationV1(
                adapter_pin=operation.adapter_pin,
                source_id=operation.source_id,
                config_version_id=operation.config_version_id,
                operation=ValidationOperation.VALIDATE_CONNECTION,
                outcome=ValidationOutcome.FAILED,
                facts=_validation_facts(Availability.UNAVAILABLE, failure.code),
                error=failure,
            )
        return TechnicalValidationV1(
            adapter_pin=operation.adapter_pin,
            source_id=operation.source_id,
            config_version_id=operation.config_version_id,
            operation=ValidationOperation.VALIDATE_CONNECTION,
            outcome=ValidationOutcome.SUCCEEDED,
            facts=_validation_facts(Availability.AVAILABLE),
            error=None,
        )

    def discover(self, operation: ConnectorOperationV1) -> TechnicalDiscoveryPageV1:
        self._require_operation(operation, "DISCOVER_STRUCTURE")
        run_id = operation.discovery_run_id
        if run_id is None:  # pragma: no cover - contract validation already guarantees this
            raise ValueError("discovery run identity is required")
        offset = _cursor_offset(operation)
        try:
            connection_info = self._connection_info(operation)
            assert_metadata_only((DISCOVERY_QUERY,))
            with self._connect(**connection_info, autocommit=False) as connection:
                connection.execute("SET TRANSACTION READ ONLY")
                cursor = connection.cursor()
                cursor.execute(
                    DISCOVERY_QUERY,
                    (list(operation.include_schemas), operation.page_size + 1, offset),
                )
                rows = list(cursor.fetchmany(operation.page_size + 1))
                connection.rollback()
        except Exception as error:
            raise PostgreSQLAdapterOperationError(
                _normalize_failure(error, operation="DISCOVER_STRUCTURE", attempt=operation.attempt)
            ) from None

        has_more = len(rows) > operation.page_size
        items = tuple(_technical_item(row) for row in rows[: operation.page_size])
        payload = json.dumps(
            [item.model_dump(mode="json", by_alias=True) for item in items],
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        next_cursor = None
        if has_more:
            next_cursor = BoundCursorV1(
                cursor_kind="postgresql-offset",
                opaque_value=str(offset + operation.page_size),
                binding_checksum=_binding_checksum(operation),
            )
        return TechnicalDiscoveryPageV1(
            organization_id=operation.organization_id,
            adapter_pin=M03AdapterPinV1.model_validate(operation.adapter_pin.model_dump()),
            source_id=operation.source_id,
            config_version_id=operation.config_version_id,
            discovery_run_id=run_id,
            page_id=f"{run_id}:{operation.page_sequence}",
            page_sequence=operation.page_sequence,
            page_fingerprint=hashlib.sha256(payload).hexdigest(),
            page_byte_size=max(1, len(payload)),
            items=items,
            ordering="CANONICAL_IDENTITY",
            coverage_delta=CoverageDeltaV1(
                completed_scopes=operation.include_schemas if not has_more else (),
            ),
            next_cursor=next_cursor,
            is_last_page=not has_more,
        )

    def close(self, operation_id: str) -> None:
        del operation_id

    def _require_operation(self, operation: ConnectorOperationV1, expected: str) -> None:
        if operation.operation != expected:
            raise ValueError(f"operation must be {expected}")
        self.resolve_exact(operation.adapter_pin)

    def _connection_info(self, operation: ConnectorOperationV1) -> dict[str, object]:
        credential = self._credentials.resolve(operation.credential_ref_id)
        sslmode = {
            "REQUIRE": "require",
            "VERIFY_FULL": "verify-full",
            "VERIFY_CA": "verify-ca",
            "DISABLED_LOCAL_ONLY": "disable",
        }[operation.endpoint.tls_mode]
        return {
            "host": operation.endpoint.host,
            "port": operation.endpoint.port,
            "dbname": operation.endpoint.database,
            "user": credential.username,
            "password": credential.password,
            "sslmode": sslmode,
            "connect_timeout": 5,
        }


def _validation_facts(
    status: Availability, detail: str | None = None
) -> tuple[ValidationFactV1, ...]:
    return tuple(
        ValidationFactV1(name=name, status=status, detail=detail)
        for name in (
            "connection",
            "tls",
            "authentication",
            "metadata_authorization",
            "protocol",
        )
    )


def _normalize_failure(
    error: Exception, *, operation: str, attempt: int
) -> NormalizedAdapterErrorV1:
    category = ErrorCategory.INTERNAL
    code = "L1-POSTGRESQL-FAILED"
    message = "PostgreSQL operation failed"
    retryable = False
    lowered = str(error).lower()
    causes: list[BaseException] = []
    current: BaseException | None = error
    while current is not None and current not in causes:
        causes.append(current)
        current = current.__cause__ or current.__context__

    if isinstance(error, LookupError):
        category, code, message = (
            ErrorCategory.CONFIG,
            "L1-CREDENTIAL-UNAVAILABLE",
            "PostgreSQL credential reference could not be resolved",
        )
    elif (
        isinstance(error, psycopg.errors.InvalidPassword)
        or getattr(error, "sqlstate", None) == "28P01"
    ):
        category, code, message = (
            ErrorCategory.AUTHENTICATION,
            "L1-AUTH-FAILED",
            "PostgreSQL authentication failed",
        )
    elif (
        isinstance(error, psycopg.errors.InsufficientPrivilege)
        or getattr(error, "sqlstate", None) == "42501"
    ):
        category, code, message = (
            ErrorCategory.AUTHORIZATION,
            "L1-METADATA-PERMISSION-DENIED",
            "PostgreSQL metadata permission was denied",
        )
    elif "ssl" in lowered or "tls" in lowered or "certificate" in lowered:
        category, code, message = (
            ErrorCategory.TLS,
            "L1-TLS-FAILED",
            "PostgreSQL TLS validation failed",
        )
    elif any(isinstance(item, (TimeoutError, socket.timeout)) for item in causes):
        category, code, message, retryable = (
            ErrorCategory.TIMEOUT,
            "L1-CONNECTION-TIMEOUT",
            "PostgreSQL connection timed out",
            True,
        )
    elif any(isinstance(item, socket.gaierror) for item in causes):
        category, code, message, retryable = (
            ErrorCategory.DNS,
            "L1-DNS-FAILED",
            "PostgreSQL host could not be resolved",
            True,
        )
    elif isinstance(error, psycopg.OperationalError):
        category, code, message, retryable = (
            ErrorCategory.NETWORK,
            "L1-NETWORK-UNREACHABLE",
            "PostgreSQL endpoint is unreachable",
            True,
        )

    fingerprint_input = (
        f"{type(error).__module__}.{type(error).__qualname__}:{getattr(error, 'sqlstate', '')}"
    )
    return NormalizedAdapterErrorV1(
        code=code,
        category=category,
        retryable=retryable,
        message=message,
        operation=operation,
        attempt=attempt,
        cause_fingerprint=hashlib.sha256(fingerprint_input.encode("utf-8")).hexdigest(),
        provider_status=cast(str | None, getattr(error, "sqlstate", None)),
    )


def _binding_checksum(operation: ConnectorOperationV1) -> str:
    value = ":".join(
        (
            operation.organization_id,
            str(operation.source_id),
            str(operation.config_version_id),
            str(operation.discovery_run_id),
            operation.adapter_pin.key,
            operation.adapter_pin.version,
            operation.adapter_pin.checksum,
            ",".join(operation.include_schemas),
        )
    )
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _cursor_offset(operation: ConnectorOperationV1) -> int:
    if operation.cursor is None:
        return 0
    if operation.cursor.cursor_kind != "postgresql-offset":
        raise ValueError("discovery cursor kind is invalid")
    if operation.cursor.binding_checksum != _binding_checksum(operation):
        raise ValueError("discovery cursor belongs to another operation")
    try:
        offset = int(operation.cursor.opaque_value)
    except ValueError as error:
        raise ValueError("discovery cursor offset is invalid") from error
    if offset < 0:
        raise ValueError("discovery cursor offset is invalid")
    return offset


def _technical_item(row: tuple[object, ...]) -> TechnicalItemV1:
    from data_platform.layer1.validation_discovery.contracts.v1.common import (
        CanonicalAttributesV1,
    )

    (
        kind,
        identity,
        parent_identity,
        ordinal,
        relation_kind,
        native_type,
        nullable,
        default_expression,
        constraint_kind,
        column_identities,
        unique,
        index_kind,
        referenced_relation_identity,
        referenced_column_identities,
    ) = row
    return TechnicalItemV1(
        kind=cast(Any, str(kind)),
        identity=str(identity),
        parent_identity=str(parent_identity) if parent_identity is not None else None,
        ordinal=int(cast(int, ordinal)) if ordinal is not None else None,
        attributes=CanonicalAttributesV1(
            relation_kind=str(relation_kind) if relation_kind is not None else None,
            native_type=str(native_type) if native_type is not None else None,
            nullable=cast(bool | None, nullable),
            default_expression=(
                str(default_expression) if default_expression is not None else None
            ),
            constraint_kind=str(constraint_kind) if constraint_kind is not None else None,
            column_identities=tuple(str(value) for value in cast(list[object], column_identities)),
            unique=cast(bool | None, unique),
            index_kind=str(index_kind) if index_kind is not None else None,
            referenced_relation_identity=(
                str(referenced_relation_identity)
                if referenced_relation_identity is not None
                else None
            ),
            referenced_column_identities=tuple(
                str(value) for value in cast(list[object], referenced_column_identities)
            ),
        ),
    )
