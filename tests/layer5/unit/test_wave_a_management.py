from dataclasses import replace
from pathlib import Path

import pytest

from data_platform.layer1.connector_adapters.application.catalog import ConnectorCatalogService
from data_platform.layer1.connector_adapters.domain.catalog import (
    ConnectorAction,
    ConnectorDefinitionCatalog,
    RuntimeStatus,
    canonical_connector_catalog,
)
from data_platform.layer5.management_gateway.application import GatewayUnavailable
from data_platform.layer5.management_gateway.wave_a import PersistentWaveAManager


def _catalog() -> ConnectorCatalogService:
    promoted = []
    for item in canonical_connector_catalog().list():
        if item.key in {"mongodb", "s3-compatible", "google-drive"}:
            item = replace(
                item,
                runtime_status=RuntimeStatus.AVAILABLE,
                adapter_available=True,
                config_schema_version="1.0",
                allowed_actions=frozenset(
                    {
                        ConnectorAction.VIEW,
                        ConnectorAction.CREATE_SOURCE,
                        ConnectorAction.VALIDATE,
                        ConnectorAction.DISCOVER,
                    }
                ),
                disabled_reason=None,
            )
        promoted.append(item)
    return ConnectorCatalogService(ConnectorDefinitionCatalog(tuple(promoted)))


def _body(connector: str, key: str, path: str) -> dict[str, object]:
    return {
        "connector_key": connector,
        "source_key": key,
        "display_name": key,
        "credential_ref": f"vault://wave-a/{key}",
        "technical_owner_id": "operator",
        "endpoint": {"value": "provider.internal"},
        "scope": {"path": path},
    }


def test_manager_persists_sources_runs_and_two_golden_result_shapes(tmp_path: Path) -> None:
    snapshot = tmp_path / "wave-a.json"
    manager = PersistentWaveAManager(_catalog(), snapshot)
    mongo = manager.create_source(_body("mongodb", "mongo-orders", "sales"))
    pdf = manager.create_source(_body("s3-compatible", "s3-docs", "documents/report.pdf"))
    csv = manager.create_source(_body("google-drive", "drive-table", "tables/orders.csv"))
    assert mongo["credential_ref"].startswith("****") and "vault" not in str(mongo)

    for source in (mongo, pdf, csv):
        validation = manager.request_run(source["source_id"], "validate")
        assert manager.run(validation["run_id"])["state"] == "RUNNING"
        assert manager.run(validation["run_id"])["state"] == "SUCCEEDED"
        discovery = manager.request_run(source["source_id"], "discover")
        manager.run(discovery["run_id"])
        assert manager.run(discovery["run_id"])["state"] == "SUCCEEDED"

    restored = PersistentWaveAManager(_catalog(), snapshot)
    assert len(restored.list_sources()[0]) == 3
    assert restored.source(mongo["source_id"])["assets"][0]["kind"] == "COLLECTION"
    assert restored.source(pdf["source_id"])["assets"][0]["eligibility_state"] == "ELIGIBLE"
    assert restored.source(csv["source_id"])["assets"][0]["eligibility_state"] == "OUT_OF_SCOPE"


def test_manager_guards_catalog_secrets_duplicates_and_terminal_actions(tmp_path: Path) -> None:
    manager = PersistentWaveAManager(_catalog(), tmp_path / "state.json")
    with pytest.raises(GatewayUnavailable) as denied:
        manager.create_source(_body("postgresql", "legacy", "public"))
    assert denied.value.code == "L1-CONNECTOR-CATALOG-ONLY"
    unsafe = _body("mongodb", "unsafe", "db")
    unsafe["password"] = "raw"  # noqa: S105 - intentional secret-canary input
    with pytest.raises(GatewayUnavailable):
        manager.create_source(unsafe)
    bad_ref = _body("mongodb", "bad-ref", "db")
    bad_ref["credential_ref"] = "password=raw"
    with pytest.raises(GatewayUnavailable):
        manager.create_source(bad_ref)
    source = manager.create_source(_body("mongodb", "duplicate", "db"))
    with pytest.raises(GatewayUnavailable):
        manager.create_source(_body("mongodb", "duplicate", "db"))
    run = manager.request_run(source["source_id"], "discover")
    manager.run(run["run_id"])
    manager.run(run["run_id"])
    with pytest.raises(GatewayUnavailable):
        manager.cancel(run["run_id"])
    retried = manager.retry(run["run_id"])
    assert retried["run_id"] != run["run_id"]
    with pytest.raises(GatewayUnavailable):
        manager.source("missing")
    with pytest.raises(GatewayUnavailable):
        manager.run("missing")
