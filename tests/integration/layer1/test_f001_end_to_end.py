"""Real vertical acceptance path for the complete F001 product slice."""

from __future__ import annotations

import os
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from scripts.dev import (
    apply_crm_fixture,
    collect_doctor_report,
    get_source_asset,
    list_source_asset_versions,
    list_source_assets,
    prepare_environment,
    register_postgresql_source,
    submit_layer1_operation,
)

from integration.smoke_support import service_database_lines, smoke_config


def _docker_enabled() -> bool:
    return os.environ.get("RUN_F000_DOCKER_TESTS") == "1"


def _source_id(registration: dict[str, object]) -> UUID:
    source = registration.get("source")
    assert isinstance(source, dict)
    assert source["lifecycle"] == "DRAFT"
    assert source["health"] == "UNKNOWN"
    return UUID(str(source["source_id"]))


def _identity(asset: dict[str, object]) -> tuple[str, str]:
    return str(asset["asset_id"]), str(asset["fingerprint"])


def _document(value: object) -> dict[str, Any]:
    assert isinstance(value, dict)
    return cast(dict[str, Any], value)


@pytest.mark.integration
@pytest.mark.e2e
@pytest.mark.skipif(not _docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_register_test_discover_view_unchanged_and_drift() -> None:
    config = smoke_config()
    prepared = prepare_environment(config, report=collect_doctor_report(config))
    try:
        prepared.orchestrator.migrate()
        fixture_v1 = apply_crm_fixture(config, version="v1")
        assert service_database_lines(
            config,
            "crm-db",
            config.crm_database,
            config.crm_user,
            "SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole "
            "FROM pg_roles WHERE rolname = 'crm_metadata_reader'",
        ) == ["t|f|f|f"]
        prepared.orchestrator.start_applications()
        registration = register_postgresql_source(
            config,
            name=f"crm-e2e-{uuid4().hex[:8]}",
            host="crm-db",
            port=5432,
            database_name=config.crm_database,
            credential_ref="local://crm-demo",
            ssl_mode="disable",
            allow_schema="public",
            allow_object="*",
            deny_object="audit_log",
        )
        source_id = _source_id(registration)

        connection = submit_layer1_operation(
            config,
            source_id=source_id,
            operation="connection-tests",
            idempotency_key=f"connection-{uuid4().hex}",
            wait=True,
        )
        assert connection["state"] == "succeeded"
        assert connection["configuration_version"] == 1

        discovery_key = f"discovery-{uuid4().hex}"
        initial_run = submit_layer1_operation(
            config,
            source_id=source_id,
            operation="discoveries",
            idempotency_key=discovery_key,
            wait=True,
        )
        assert initial_run["state"] == "succeeded"
        assert initial_run["configuration_version"] == initial_run["scope_version"] == 1
        assert initial_run["result"] == {
            "asset_count": 5,
            "changed_count": 5,
            "unchanged_count": 0,
            "not_observed_count": 0,
        }

        initial_assets = list_source_assets(config, source_id=source_id)
        by_name = {
            str(_document(asset["external_identity"])["object_name"]): asset
            for asset in initial_assets
        }
        assert set(by_name) == {
            "customer",
            "product",
            "orders",
            "order_item",
            "customer_order_summary",
        }
        assert len({_identity(asset) for asset in initial_assets}) == 5
        assert {asset["last_observed_run_id"] for asset in initial_assets} == {
            initial_run["run_id"]
        }

        customer_v1 = get_source_asset(config, source_id=source_id, name="customer")
        customer_asset = _document(customer_v1["asset"])
        customer_metadata = _document(customer_v1["metadata"])
        customer_fields = cast(list[dict[str, Any]], customer_metadata["fields"])
        assert customer_asset["asset_type"] == "TABLE"
        assert customer_asset["current_version"] == 1
        assert [field["name"] for field in customer_fields] == [
            "id",
            "name",
            "email",
            "profile",
            "created_at",
        ]
        assert customer_fields[0]["primary_key_ordinal"] == 1
        assert customer_fields[3]["canonical_datatype"] == "JSON"

        orders = get_source_asset(config, source_id=source_id, name="orders")
        order_metadata = _document(orders["metadata"])
        relationships = cast(list[dict[str, Any]], order_metadata["relationships"])
        relationship_statuses = {
            _document(relationship["target"])["object_name"]: relationship["resolution_status"]
            for relationship in relationships
        }
        assert relationship_statuses == {"customer": "RESOLVED", "audit_log": "EXTERNAL"}

        replay = submit_layer1_operation(
            config,
            source_id=source_id,
            operation="discoveries",
            idempotency_key=discovery_key,
            wait=True,
        )
        assert replay["run_id"] == initial_run["run_id"]

        unchanged_run = submit_layer1_operation(
            config,
            source_id=source_id,
            operation="discoveries",
            idempotency_key=f"unchanged-{uuid4().hex}",
            wait=True,
        )
        assert unchanged_run["result"] == {
            "asset_count": 5,
            "changed_count": 0,
            "unchanged_count": 5,
            "not_observed_count": 0,
        }
        unchanged_assets = list_source_assets(config, source_id=source_id)
        assert {_identity(asset) for asset in unchanged_assets} == {
            _identity(asset) for asset in initial_assets
        }
        assert len(list_source_asset_versions(config, source_id=source_id, name="customer")) == 1

        fixture_v2 = apply_crm_fixture(config, drift="add-loyalty-tier")
        drift_run = submit_layer1_operation(
            config,
            source_id=source_id,
            operation="discoveries",
            idempotency_key=f"drift-{uuid4().hex}",
            wait=True,
        )
        assert drift_run["result"] == {
            "asset_count": 5,
            "changed_count": 1,
            "unchanged_count": 4,
            "not_observed_count": 0,
        }
        customer_v2 = get_source_asset(config, source_id=source_id, name="customer")
        customer_v2_asset = _document(customer_v2["asset"])
        assert customer_v2_asset["asset_id"] == customer_asset["asset_id"]
        assert customer_v2_asset["fingerprint"] != customer_asset["fingerprint"]
        versions = list_source_asset_versions(config, source_id=source_id, name="customer")
        assert [version["version_number"] for version in versions] == [2, 1]
        assert versions[0]["creating_run_id"] == drift_run["run_id"]
        assert versions[0]["diff"] == [
            {
                "change_type": "FIELD_ADDED",
                "subject": "loyalty_tier",
                "before": None,
                "after": {
                    "name": "loyalty_tier",
                    "ordinal_position": 6,
                    "source_datatype": "text",
                    "declared_type_identity": {
                        "schema_name": "pg_catalog",
                        "type_name": "text",
                        "category": "S",
                    },
                    "canonical_datatype": "STRING",
                    "nullable": True,
                    "primary_key_ordinal": None,
                    "safe_default_expression": None,
                    "comment": None,
                },
            }
        ]
        assert fixture_v1["sha256"] != fixture_v2["sha256"]
    finally:
        config.orchestrator.destroy_test_resources()
