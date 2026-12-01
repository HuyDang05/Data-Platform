"""Public connector catalog and capability projection contracts."""

from enum import StrEnum
from typing import Literal

from pydantic import Field, model_validator

from .common import StrictContract


class ProjectScope(StrEnum):
    THESIS_CORE = "THESIS_CORE"
    CATALOG_ONLY = "CATALOG_ONLY"


class RuntimeStatus(StrEnum):
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"
    BETA = "BETA"
    DISABLED = "DISABLED"
    AVAILABLE = "AVAILABLE"


class AcceptedDataKind(StrEnum):
    NOSQL = "NOSQL"
    UNSTRUCTURED_FILE = "UNSTRUCTURED_FILE"


class AllowedAction(StrEnum):
    VIEW = "VIEW"
    CREATE_SOURCE = "CREATE_SOURCE"
    VALIDATE = "VALIDATE"
    DISCOVER = "DISCOVER"
    PUBLISH = "PUBLISH"


class AssetEligibility(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


ConnectorKey = Literal[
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
]


class ConnectorDefinitionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    key: ConnectorKey
    name_en: str = Field(min_length=1, max_length=120)
    name_vi: str | None = Field(default=None, min_length=1, max_length=120)
    provider: str = Field(min_length=1, max_length=120)
    project_scope: ProjectScope
    runtime_status: RuntimeStatus
    native_category: str = Field(min_length=1, max_length=80)
    native_capabilities: frozenset[str]
    accepted_data_kinds: frozenset[AcceptedDataKind]
    adapter_available: bool
    config_schema_version: str | None = None
    icon_ref: str = Field(pattern=r"^connector:[a-z0-9-]+$")
    documentation_summary: str = Field(min_length=1, max_length=500)
    allowed_actions: frozenset[AllowedAction]
    disabled_reason: str | None = Field(default=None, min_length=1, max_length=500)

    @model_validator(mode="after")
    def validate_capability_consistency(self) -> "ConnectorDefinitionV1":
        mutations = self.allowed_actions - {AllowedAction.VIEW}
        if self.project_scope is ProjectScope.CATALOG_ONLY and (
            self.accepted_data_kinds or mutations
        ):
            raise ValueError("catalog-only connector cannot expose thesis mutations")
        if self.runtime_status is RuntimeStatus.AVAILABLE and (
            not self.adapter_available or not self.accepted_data_kinds
        ):
            raise ValueError("AVAILABLE requires adapter and accepted data kind")
        if self.runtime_status is not RuntimeStatus.AVAILABLE and mutations:
            raise ValueError("mutations require AVAILABLE runtime status")
        return self


class ConnectorCatalogV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    definitions: tuple[ConnectorDefinitionV1, ...] = Field(min_length=15, max_length=15)

    @model_validator(mode="after")
    def validate_partition(self) -> "ConnectorCatalogV1":
        keys = {item.key for item in self.definitions}
        if len(keys) != 15:
            raise ValueError("catalog requires 15 unique keys")
        core = sum(item.project_scope is ProjectScope.THESIS_CORE for item in self.definitions)
        if core != 6:
            raise ValueError("catalog requires six thesis-core definitions")
        return self


class ConnectorCapabilityDecisionV1(StrictContract):
    schema_version: Literal["1.0"] = "1.0"
    connector_key: str
    requested_action: AllowedAction
    requested_data_kind: AcceptedDataKind | None = None
    allowed: bool
    allowed_actions: frozenset[AllowedAction]
    code: str = Field(pattern=r"^L1-CONNECTOR-[A-Z0-9-]+$")
    reason: str = Field(min_length=1, max_length=500)
