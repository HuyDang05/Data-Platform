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
    MetadataCollectionError,
    SourceAuthenticationError,
    SourcePermissionError,
)
from data_platform.layer1.domain.metadata import (
    AssetType,
    DeclaredTypeIdentity,
    ExternalIdentity,
    TechnicalAssetObservation,
    TechnicalFieldObservation,
    TechnicalRelationshipObservation,
)
from data_platform.layer1.domain.scope import DiscoveryScope, ObjectType, ScopeEffect
from data_platform.layer1.domain.source import SourceConfiguration
from data_platform.shared.kernel.clock import Clock

_RELATION_INVENTORY_SQL = """
SELECT
    c.oid,
    n.nspname,
    c.relname,
    c.relkind,
    obj_description(c.oid, 'pg_class'),
    has_schema_privilege(current_user, n.oid, 'USAGE'),
    has_table_privilege(current_user, c.oid, 'SELECT')
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'p', 'v')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
  AND n.nspname !~ '^pg_(toast|temp)'
ORDER BY n.nspname, c.relname
"""

_FIELD_SQL = """
SELECT
    a.attrelid,
    a.attname,
    a.attnum,
    pg_catalog.format_type(a.atttypid, a.atttypmod),
    tn.nspname,
    t.typname,
    t.typcategory,
    a.attnotnull,
    pg_catalog.pg_get_expr(d.adbin, d.adrelid),
    pg_catalog.col_description(a.attrelid, a.attnum)
FROM pg_catalog.pg_attribute AS a
JOIN pg_catalog.pg_type AS t ON t.oid = a.atttypid
JOIN pg_catalog.pg_namespace AS tn ON tn.oid = t.typnamespace
LEFT JOIN pg_catalog.pg_attrdef AS d
    ON d.adrelid = a.attrelid AND d.adnum = a.attnum
WHERE a.attrelid = ANY(%s::oid[])
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY a.attrelid, a.attnum
"""

_CONSTRAINT_SQL = """
SELECT
    c.conrelid,
    c.contype,
    c.oid,
    position.ordinal,
    source_column.attname,
    target_namespace.nspname,
    target_relation.relname,
    target_column.attname
FROM pg_catalog.pg_constraint AS c
JOIN LATERAL generate_subscripts(c.conkey, 1) AS position(ordinal) ON true
JOIN pg_catalog.pg_attribute AS source_column
    ON source_column.attrelid = c.conrelid
   AND source_column.attnum = c.conkey[position.ordinal]
LEFT JOIN pg_catalog.pg_class AS target_relation ON target_relation.oid = c.confrelid
LEFT JOIN pg_catalog.pg_namespace AS target_namespace
    ON target_namespace.oid = target_relation.relnamespace
LEFT JOIN pg_catalog.pg_attribute AS target_column
    ON target_column.attrelid = c.confrelid
   AND target_column.attnum = c.confkey[position.ordinal]
WHERE c.conrelid = ANY(%s::oid[])
  AND c.contype IN ('p', 'f')
ORDER BY c.conrelid, c.contype, c.oid, position.ordinal
"""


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
        remaining = (deadline_at - self._clock.now()).total_seconds()
        if remaining <= 0:
            raise DependencyUnavailableError("Discovery deadline was exceeded")
        connect_timeout = max(1, min(self._max_connect_seconds, math.ceil(remaining)))
        statement_timeout = max(1, math.floor(remaining * 1000))
        try:
            with psycopg.connect(
                host=configuration.host,
                port=configuration.port,
                dbname=configuration.database_name,
                user=credential.username,
                password=credential.password,
                sslmode=configuration.ssl_mode.value,
                connect_timeout=connect_timeout,
                options=(
                    f"-c default_transaction_read_only=on -c statement_timeout={statement_timeout}"
                ),
                autocommit=False,
            ) as connection:
                connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                inventory = tuple(connection.execute(_RELATION_INVENTORY_SQL).fetchall())
                selected: list[tuple[int, str, str, AssetType, str | None]] = []
                for row in inventory:
                    asset_type = AssetType.VIEW if str(row[3]) == "v" else AssetType.TABLE
                    object_type = (
                        ObjectType.VIEW if asset_type is AssetType.VIEW else ObjectType.TABLE
                    )
                    schema_name = str(row[1])
                    object_name = str(row[2])
                    if not scope.includes(schema_name, object_name, object_type):
                        continue
                    if not bool(row[5]) or not bool(row[6]):
                        raise SourcePermissionError()
                    selected.append(
                        (
                            int(row[0]),
                            schema_name,
                            object_name,
                            asset_type,
                            str(row[4]) if row[4] is not None else None,
                        )
                    )

                relation_oids = [item[0] for item in selected]
                field_rows = tuple(connection.execute(_FIELD_SQL, (relation_oids,)).fetchall())
                constraint_rows = tuple(
                    connection.execute(_CONSTRAINT_SQL, (relation_oids,)).fetchall()
                )
                primary_keys: dict[tuple[int, str], int] = {}
                foreign_keys: dict[
                    tuple[int, int],
                    tuple[list[str], str, str, list[str]],
                ] = {}
                for row in constraint_rows:
                    relation_oid = int(row[0])
                    constraint_type = str(row[1])
                    ordinal = int(row[3])
                    source_column = str(row[4])
                    if constraint_type == "p":
                        primary_keys[(relation_oid, source_column)] = ordinal
                        continue
                    key = (relation_oid, int(row[2]))
                    group = foreign_keys.setdefault(
                        key,
                        ([], str(row[5]), str(row[6]), []),
                    )
                    group[0].append(source_column)
                    group[3].append(str(row[7]))

                fields_by_relation: dict[int, list[TechnicalFieldObservation]] = {
                    item[0]: [] for item in selected
                }
                for row in field_rows:
                    relation_oid = int(row[0])
                    fields_by_relation.setdefault(relation_oid, []).append(
                        TechnicalFieldObservation(
                            name=str(row[1]),
                            ordinal_position=int(row[2]),
                            source_datatype=str(row[3]),
                            declared_type_identity=DeclaredTypeIdentity(
                                schema_name=str(row[4]),
                                type_name=str(row[5]),
                                category=str(row[6]) if row[6] is not None else None,
                            ),
                            nullable=not bool(row[7]),
                            default_expression=str(row[8]) if row[8] is not None else None,
                            comment=str(row[9]) if row[9] is not None else None,
                            primary_key_ordinal=primary_keys.get((relation_oid, str(row[1]))),
                        )
                    )

                relationships_by_relation: dict[int, list[TechnicalRelationshipObservation]] = {
                    item[0]: [] for item in selected
                }
                for (relation_oid, _constraint_oid), group in foreign_keys.items():
                    relationships_by_relation.setdefault(relation_oid, []).append(
                        TechnicalRelationshipObservation(
                            source_columns=tuple(group[0]),
                            target=ExternalIdentity(
                                configuration.database_name,
                                group[1],
                                group[2],
                            ),
                            target_columns=tuple(group[3]),
                        )
                    )

                return tuple(
                    TechnicalAssetObservation(
                        identity=ExternalIdentity(
                            configuration.database_name, schema_name, object_name
                        ),
                        asset_type=asset_type,
                        object_comment=comment,
                        fields=tuple(fields_by_relation[relation_oid]),
                        relationships=tuple(relationships_by_relation[relation_oid]),
                    )
                    for relation_oid, schema_name, object_name, asset_type, comment in selected
                )
        except psycopg.errors.InvalidPassword:
            raise SourceAuthenticationError() from None
        except psycopg.errors.InsufficientPrivilege:
            raise SourcePermissionError() from None
        except psycopg.errors.InvalidCatalogName:
            raise ConfigurationError("Configured database is not available") from None
        except psycopg.OperationalError:
            raise DependencyUnavailableError() from None
        except psycopg.Error:
            raise MetadataCollectionError() from None
