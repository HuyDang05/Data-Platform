from dataclasses import replace
from pathlib import Path

import pytest

from data_platform.layer1_integration.m02_connector_adapters.application.catalog import (
    ConnectorCatalogService,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.catalog import (
    ConnectorAction,
    ConnectorDefinitionCatalog,
    RuntimeStatus,
    canonical_connector_catalog,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.sources.source_operations import (
    PersistentWaveAManager,
)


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
        "business_owner_id": "data-owner",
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
    first_page, source_cursor = restored.list_sources("", "viewer", frozenset(), 2)
    second_page, final_source_cursor = restored.list_sources(
        "", "viewer", frozenset(), 2, source_cursor
    )
    assert len(first_page) == 2 and len(second_page) == 1
    assert source_cursor is not None and final_source_cursor is None
    assert all("assets" not in item and "activity" not in item for item in first_page)
    first_candidates, candidate_cursor = restored.list_candidates(page_size=2)
    second_candidates, final_candidate_cursor = restored.list_candidates(
        cursor=candidate_cursor, page_size=2
    )
    assert len(first_candidates) == 2 and len(second_candidates) == 1
    assert candidate_cursor is not None and final_candidate_cursor is None
    assert all("assets" not in item for item in first_candidates)
    assert restored.source(mongo["source_id"])["assets"][0]["kind"] == "COLLECTION"
    assert restored.source(pdf["source_id"])["assets"][0]["eligibility_state"] == "ELIGIBLE"
    assert {item["eligibility_state"] for item in restored.source(csv["source_id"])["assets"]} == {
        "ELIGIBLE",
        "NEEDS_REVIEW",
        "OUT_OF_SCOPE",
    }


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


def _complete_discovery(manager: PersistentWaveAManager, source_id: str) -> None:
    for kind in ("validate", "discover"):
        run = manager.request_run(source_id, kind)
        manager.run(run["run_id"])
        assert manager.run(run["run_id"])["state"] == "SUCCEEDED"


@pytest.mark.parametrize(
    ("connector", "key", "path", "expected_kind"),
    [
        ("mongodb", "mongo-e2e", "sales", "NOSQL"),
        ("s3-compatible", "file-e2e", "docs/report.pdf", "UNSTRUCTURED_FILE"),
    ],
)
def test_golden_candidate_publish_handoff_and_restart(
    tmp_path: Path, connector: str, key: str, path: str, expected_kind: str
) -> None:
    snapshot = tmp_path / f"{key}.json"
    manager = PersistentWaveAManager(_catalog(), snapshot)
    source = manager.create_source(_body(connector, key, path))
    _complete_discovery(manager, source["source_id"])
    candidate = manager.list_candidates()[0][0]
    approved = manager.decide_candidate(
        candidate["candidate_id"], action="APPROVE", actor="steward", reason="evidence accepted"
    )
    assert approved["state"] == "APPROVED"
    receipt = manager.publish(
        candidate["candidate_id"],
        actor="steward",
        reason="release",
        expected_version=0,
        idempotency_key=key,
    )
    replay = manager.publish(
        candidate["candidate_id"],
        actor="steward",
        reason="release",
        expected_version=0,
        idempotency_key=key,
    )
    assert replay["receipt_id"] == receipt["receipt_id"] and replay["replayed"] is True
    assert receipt["handoff"]["accepted_data_kind"] == expected_kind
    assert "credential" not in str(receipt).lower() and "vault://" not in str(receipt)
    restored = PersistentWaveAManager(_catalog(), snapshot)
    assert restored.manifests(source["source_id"])[0][0]["manifest_id"] == receipt["manifest_id"]
    assert restored.handoff(receipt["manifest_id"])["delivery_state"] == "DELIVERED_TO_STUB"
    assert {event["action"] for event in restored.audit()[0]} >= {
        "SOURCE_CREATED",
        "MANIFEST_PUBLISHED",
    }


def test_review_and_publication_negative_gates(tmp_path: Path) -> None:
    manager = PersistentWaveAManager(_catalog(), tmp_path / "negative.json")
    unknown = manager.create_source(_body("google-drive", "review-file", "docs/blob.bin"))
    _complete_discovery(manager, unknown["source_id"])
    candidate_summary = manager.list_candidates()[0][0]
    candidate = manager.candidate(candidate_summary["candidate_id"])
    with pytest.raises(GatewayUnavailable, match="resolved"):
        manager.decide_candidate(
            candidate["candidate_id"], action="APPROVE", actor="steward", reason="too soon"
        )
    review_asset = next(
        item for item in candidate["assets"] if item["eligibility_state"] == "NEEDS_REVIEW"
    )
    reviewed = manager.review_asset(
        candidate["candidate_id"],
        review_asset["asset_id"],
        decision="ELIGIBLE",
        actor="steward",
        reason="bounded inspection confirmed",
    )
    reviewed_asset = next(
        item for item in reviewed["assets"] if item["asset_id"] == review_asset["asset_id"]
    )
    assert reviewed_asset["review"]["audit_evidence"]
    manager.decide_candidate(
        candidate["candidate_id"], action="APPROVE", actor="steward", reason="review complete"
    )
    with pytest.raises(GatewayUnavailable) as stale:
        manager.publish(
            candidate["candidate_id"],
            actor="steward",
            reason="release",
            expected_version=1,
            idempotency_key="stale",
        )
    assert stale.value.code == "M03-STALE-CANDIDATE"

    csv_body = _body("s3-compatible", "structured", "tables/data.csv")
    csv_body["scope"]["mime_type"] = "text/csv"
    csv = manager.create_source(csv_body)
    _complete_discovery(manager, csv["source_id"])
    out = manager.list_candidates()[0][0]
    manager.decide_candidate(
        out["candidate_id"], action="APPROVE", actor="steward", reason="classification checked"
    )
    with pytest.raises(GatewayUnavailable) as empty:
        manager.publish(
            out["candidate_id"],
            actor="steward",
            reason="release",
            expected_version=0,
            idempotency_key="out",
        )
    assert empty.value.code == "M03-NO-ELIGIBLE-ASSETS"


def test_source_list_is_organization_scoped(tmp_path: Path) -> None:
    manager = PersistentWaveAManager(_catalog(), tmp_path / "tenants.json")
    first = _body("mongodb", "org-a-source", "sales")
    first["organization_id"] = "org-a"
    second = _body("mongodb", "org-b-source", "sales")
    second["organization_id"] = "org-b"
    manager.create_source(first)
    manager.create_source(second)
    visible, _ = manager.list_sources("org-a", "viewer", frozenset({"VIEWER"}), 50)
    assert [item["source_key"] for item in visible] == ["org-a-source"]
