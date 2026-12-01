"""Public catalog contract and legacy compatibility tests."""

import json
from pathlib import Path

from data_platform.layer1_integration.m02_connector_adapters.contracts.v1 import (
    ConnectorCapabilityDecisionV1,
    ConnectorCatalogV1,
    ConnectorDefinitionV1,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.catalog import (
    LEGACY_SOURCE_TYPE_TO_CONNECTOR,
)

EXAMPLES = Path("specs/l1-m02-connector-adapters/contracts/examples")


def test_catalog_contract_has_exact_partition_and_round_trips() -> None:
    value = ConnectorCatalogV1.model_validate_json(
        (EXAMPLES / "connector-catalog-v1.json").read_text(encoding="utf-8")
    )
    assert len(value.definitions) == 15
    assert sum(item.project_scope.value == "THESIS_CORE" for item in value.definitions) == 6
    assert ConnectorCatalogV1.model_validate_json(value.model_dump_json()) == value


def test_definition_and_denial_examples_are_machine_verifiable() -> None:
    definition = ConnectorDefinitionV1.model_validate_json(
        (EXAMPLES / "connector-definition-v1.json").read_text(encoding="utf-8")
    )
    denial = ConnectorCapabilityDecisionV1.model_validate(
        json.loads((EXAMPLES / "connector-capability-decision-v1.json").read_text())
    )
    assert definition.key == "mongodb"
    assert denial.allowed is False and denial.code == "L1-CONNECTOR-CATALOG-ONLY"


def test_legacy_source_types_remain_readable_without_creating_a_sixteenth_card() -> None:
    assert LEGACY_SOURCE_TYPE_TO_CONNECTOR == {
        "POSTGRESQL": "postgresql",
        "MONGODB": "mongodb",
        "S3_COMPATIBLE": "s3-compatible",
        "GOOGLE_DRIVE": "google-drive",
        "REST_OPENAPI": "rest-api",
        "MCP_SERVER": None,
    }
