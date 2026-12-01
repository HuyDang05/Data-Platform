"""Canonical connector definitions and server-side capability policy."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ProjectScope(StrEnum):
    THESIS_CORE = "THESIS_CORE"
    CATALOG_ONLY = "CATALOG_ONLY"


class RuntimeStatus(StrEnum):
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    BETA = "BETA"
    DISABLED = "DISABLED"
    AVAILABLE = "AVAILABLE"


class NativeCategory(StrEnum):
    NOSQL_DATABASE = "NOSQL_DATABASE"
    OBJECT_STORAGE = "OBJECT_STORAGE"
    COLLABORATIVE_FILE_STORAGE = "COLLABORATIVE_FILE_STORAGE"
    ENTERPRISE_DOCUMENT_STORAGE = "ENTERPRISE_DOCUMENT_STORAGE"
    RELATIONAL_DATABASE = "RELATIONAL_DATABASE"
    CLOUD_DATA_WAREHOUSE = "CLOUD_DATA_WAREHOUSE"
    STREAMING_MESSAGING = "STREAMING_MESSAGING"
    SAAS_CRM = "SAAS_CRM"
    API = "API"
    BI_DASHBOARD = "BI_DASHBOARD"


class DataKind(StrEnum):
    NOSQL = "NOSQL"
    UNSTRUCTURED_FILE = "UNSTRUCTURED_FILE"


class ConnectorAction(StrEnum):
    VIEW = "VIEW"
    CREATE_SOURCE = "CREATE_SOURCE"
    VALIDATE = "VALIDATE"
    DISCOVER = "DISCOVER"
    PUBLISH = "PUBLISH"


MUTATING_ACTIONS = frozenset(
    {
        ConnectorAction.CREATE_SOURCE,
        ConnectorAction.VALIDATE,
        ConnectorAction.DISCOVER,
        ConnectorAction.PUBLISH,
    }
)


@dataclass(frozen=True, slots=True)
class ConnectorDefinition:
    key: str
    name_en: str
    name_vi: str | None
    provider: str
    project_scope: ProjectScope
    runtime_status: RuntimeStatus
    native_category: NativeCategory
    native_capabilities: frozenset[str]
    accepted_data_kinds: frozenset[DataKind]
    adapter_available: bool
    config_schema_version: str | None
    icon_ref: str
    documentation_summary: str
    allowed_actions: frozenset[ConnectorAction]
    disabled_reason: str | None

    def __post_init__(self) -> None:
        if not self.key or not self.name_en or not self.provider:
            raise ValueError("connector identity is required")
        if not self.icon_ref.startswith("connector:"):
            raise ValueError("icon reference must use the safe connector namespace")
        if self.project_scope is ProjectScope.CATALOG_ONLY and (
            self.accepted_data_kinds or self.allowed_actions & MUTATING_ACTIONS
        ):
            raise ValueError("catalog-only connectors cannot expose thesis mutations")
        if self.runtime_status is RuntimeStatus.AVAILABLE and (
            not self.adapter_available or not self.accepted_data_kinds
        ):
            raise ValueError("available connectors require an adapter and accepted data kind")
        if (
            self.allowed_actions & MUTATING_ACTIONS
            and self.runtime_status is not RuntimeStatus.AVAILABLE
        ):
            raise ValueError("mutating actions require AVAILABLE runtime status")
        if self.runtime_status is not RuntimeStatus.AVAILABLE and not self.disabled_reason:
            raise ValueError("non-available connectors require a disabled reason")


@dataclass(frozen=True, slots=True)
class CapabilityDecision:
    connector_key: str
    action: ConnectorAction
    allowed: bool
    code: str
    reason: str
    allowed_actions: frozenset[ConnectorAction]


CATALOG_KEYS = frozenset(
    {
        "mongodb",
        "dynamodb",
        "cassandra",
        "s3-compatible",
        "google-drive",
        "sharepoint",
        "postgresql",
        "mysql",
        "snowflake",
        "bigquery",
        "kafka",
        "salesforce",
        "rest-api",
        "tableau",
        "power-bi",
    }
)


class ConnectorDefinitionCatalog:
    def __init__(self, definitions: tuple[ConnectorDefinition, ...]) -> None:
        by_key = {item.key: item for item in definitions}
        if len(by_key) != len(definitions):
            raise ValueError("connector keys must be unique")
        if frozenset(by_key) != CATALOG_KEYS:
            raise ValueError("catalog must contain exactly the approved 15 connector keys")
        core = sum(item.project_scope is ProjectScope.THESIS_CORE for item in definitions)
        catalog_only = sum(item.project_scope is ProjectScope.CATALOG_ONLY for item in definitions)
        if (core, catalog_only) != (6, 9):
            raise ValueError("catalog must contain exactly six core and nine catalog-only entries")
        self._by_key = by_key

    def list(self) -> tuple[ConnectorDefinition, ...]:
        return tuple(self._by_key[key] for key in sorted(self._by_key))

    def get(self, key: str) -> ConnectorDefinition | None:
        return self._by_key.get(key)

    def evaluate(
        self,
        key: str,
        action: ConnectorAction,
        *,
        compatible_binding: bool,
        requested_data_kind: DataKind | None = None,
    ) -> CapabilityDecision:
        definition = self.get(key)
        if definition is None:
            return CapabilityDecision(
                key,
                action,
                False,
                "L1-CONNECTOR-NOT-FOUND",
                "connector is not in the canonical catalog",
                frozenset(),
            )
        if action is ConnectorAction.VIEW:
            return CapabilityDecision(
                key,
                action,
                True,
                "L1-CONNECTOR-ACTION-ALLOWED",
                "connector is visible in the catalog",
                definition.allowed_actions,
            )
        if definition.project_scope is ProjectScope.CATALOG_ONLY:
            code, reason = (
                "L1-CONNECTOR-CATALOG-ONLY",
                "connector is catalog-only in the thesis scope",
            )
        elif definition.runtime_status is not RuntimeStatus.AVAILABLE:
            code, reason = (
                "L1-CONNECTOR-NOT-AVAILABLE",
                definition.disabled_reason or "connector is not available",
            )
        elif not definition.adapter_available or not compatible_binding:
            code, reason = (
                "L1-CONNECTOR-ADAPTER-NOT-AVAILABLE",
                "a compatible executable adapter is not available",
            )
        elif (
            requested_data_kind is None or requested_data_kind not in definition.accepted_data_kinds
        ):
            code, reason = (
                "L1-CONNECTOR-DATA-KIND-UNSUPPORTED",
                "requested data kind is not accepted",
            )
        elif action not in definition.allowed_actions:
            code, reason = "L1-CONNECTOR-ACTION-DENIED", "action is not allowed for this connector"
        else:
            return CapabilityDecision(
                key,
                action,
                True,
                "L1-CONNECTOR-ACTION-ALLOWED",
                "action is allowed",
                definition.allowed_actions,
            )
        return CapabilityDecision(key, action, False, code, reason, definition.allowed_actions)


def canonical_connector_catalog() -> ConnectorDefinitionCatalog:
    unavailable = "Connector has no reviewed executable conformance evidence."
    catalog_only = "Catalog visibility only; connection is outside the current thesis scope."

    def definition(
        key: str,
        name: str,
        provider: str,
        scope: ProjectScope,
        category: NativeCategory,
        capabilities: tuple[str, ...],
        kinds: tuple[DataKind, ...] = (),
        beta: bool = False,
        available: bool = False,
    ) -> ConnectorDefinition:
        runtime_status = (
            RuntimeStatus.AVAILABLE
            if available
            else RuntimeStatus.BETA
            if beta
            else RuntimeStatus.NOT_IMPLEMENTED
        )
        actions = (
            frozenset(
                {
                    ConnectorAction.VIEW,
                    ConnectorAction.CREATE_SOURCE,
                    ConnectorAction.VALIDATE,
                    ConnectorAction.DISCOVER,
                }
            )
            if available
            else frozenset({ConnectorAction.VIEW})
        )
        return ConnectorDefinition(
            key=key,
            name_en=name,
            name_vi=None,
            provider=provider,
            project_scope=scope,
            runtime_status=runtime_status,
            native_category=category,
            native_capabilities=frozenset(capabilities),
            accepted_data_kinds=frozenset(kinds),
            adapter_available=beta or available,
            config_schema_version="1.0" if beta or available else None,
            icon_ref=f"connector:{key}",
            documentation_summary=f"{name} connector definition.",
            allowed_actions=actions,
            disabled_reason=(
                None
                if available
                else "Executable metadata conformance passed; live provider and full regression "
                "gates remain pending."
                if beta
                else unavailable
                if scope is ProjectScope.THESIS_CORE
                else catalog_only
            ),
        )

    core = ProjectScope.THESIS_CORE
    shown = ProjectScope.CATALOG_ONLY
    return ConnectorDefinitionCatalog(
        (
            definition(
                "mongodb",
                "MongoDB",
                "MongoDB Inc.",
                core,
                NativeCategory.NOSQL_DATABASE,
                ("DATABASE", "COLLECTION", "VALIDATOR", "INDEX"),
                (DataKind.NOSQL,),
                available=True,
            ),
            definition(
                "dynamodb",
                "Amazon DynamoDB",
                "AWS",
                core,
                NativeCategory.NOSQL_DATABASE,
                ("TABLE", "KEY_SCHEMA", "INDEX", "STREAM_METADATA"),
                (DataKind.NOSQL,),
                True,
            ),
            definition(
                "cassandra",
                "Apache Cassandra",
                "Apache",
                core,
                NativeCategory.NOSQL_DATABASE,
                ("CLUSTER", "KEYSPACE", "TABLE", "COLUMN", "INDEX"),
                (DataKind.NOSQL,),
                True,
            ),
            definition(
                "s3-compatible",
                "Amazon S3 / S3-compatible",
                "AWS / compatible",
                core,
                NativeCategory.OBJECT_STORAGE,
                ("BUCKET", "PREFIX", "OBJECT_METADATA", "VERSION"),
                (DataKind.UNSTRUCTURED_FILE,),
                True,
            ),
            definition(
                "google-drive",
                "Google Drive",
                "Google",
                core,
                NativeCategory.COLLABORATIVE_FILE_STORAGE,
                ("DRIVE", "FOLDER", "FILE_METADATA", "PERMISSION_SUMMARY"),
                (DataKind.UNSTRUCTURED_FILE,),
                True,
            ),
            definition(
                "sharepoint",
                "Microsoft SharePoint",
                "Microsoft",
                core,
                NativeCategory.ENTERPRISE_DOCUMENT_STORAGE,
                ("SITE", "LIBRARY", "FOLDER", "FILE_METADATA"),
                (DataKind.UNSTRUCTURED_FILE,),
                True,
            ),
            definition(
                "postgresql",
                "PostgreSQL",
                "PostgreSQL community",
                shown,
                NativeCategory.RELATIONAL_DATABASE,
                ("SCHEMA_METADATA",),
            ),
            definition(
                "mysql",
                "MySQL",
                "Oracle",
                shown,
                NativeCategory.RELATIONAL_DATABASE,
                ("SCHEMA_METADATA",),
            ),
            definition(
                "snowflake",
                "Snowflake",
                "Snowflake",
                shown,
                NativeCategory.CLOUD_DATA_WAREHOUSE,
                ("WAREHOUSE_METADATA",),
            ),
            definition(
                "bigquery",
                "Google BigQuery",
                "Google",
                shown,
                NativeCategory.CLOUD_DATA_WAREHOUSE,
                ("DATASET_METADATA",),
            ),
            definition(
                "kafka",
                "Apache Kafka",
                "Apache",
                shown,
                NativeCategory.STREAMING_MESSAGING,
                ("TOPIC_METADATA",),
            ),
            definition(
                "salesforce",
                "Salesforce",
                "Salesforce",
                shown,
                NativeCategory.SAAS_CRM,
                ("OBJECT_METADATA",),
            ),
            definition(
                "rest-api",
                "REST API",
                "Protocol / generic",
                shown,
                NativeCategory.API,
                ("ENDPOINT_METADATA",),
            ),
            definition(
                "tableau",
                "Tableau",
                "Salesforce",
                shown,
                NativeCategory.BI_DASHBOARD,
                ("WORKBOOK_METADATA",),
            ),
            definition(
                "power-bi",
                "Microsoft Power BI",
                "Microsoft",
                shown,
                NativeCategory.BI_DASHBOARD,
                ("REPORT_METADATA",),
            ),
        )
    )


LEGACY_SOURCE_TYPE_TO_CONNECTOR: dict[str, str | None] = {
    "POSTGRESQL": "postgresql",
    "MONGODB": "mongodb",
    "S3_COMPATIBLE": "s3-compatible",
    "GOOGLE_DRIVE": "google-drive",
    "REST_OPENAPI": "rest-api",
    "MCP_SERVER": None,
}
