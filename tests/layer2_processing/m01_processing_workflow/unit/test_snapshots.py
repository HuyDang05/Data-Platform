# ruff: noqa: ANN001

from datetime import timedelta
from uuid import UUID

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import (
    WorkflowPolicy,
    build_snapshot,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.routing import (
    resolve_asset_route,
)


def test_mongodb_snapshot_routes_m02_then_m04(manifest_event) -> None:
    policy = WorkflowPolicy(
        "default", "1.0", "a" * 64, timedelta(hours=1), timedelta(minutes=5), 3, 100
    )
    snapshot = build_snapshot(
        snapshot_id=UUID(int=1),
        assets=manifest_event.payload.published_assets,
        read_reference=manifest_event.payload.read_reference,
        policy=policy,
        started_at=manifest_event.occurred_at,
    )
    pairs = {(node.target_module, node.operation) for node in snapshot.nodes}
    assert ("L2-M02", "INGEST_RECORDS") in pairs
    assert ("L2-M04", "NORMALIZE_DATA") in pairs
    assert ("L2-M03", "EXTRACT_DOCUMENT") not in pairs
    assert all(node.target_module != "L2-M08" for node in snapshot.nodes)
    assert (
        next(node.activation_mode for node in snapshot.nodes if node.target_module == "L2-M05")
        == "MANUAL"
    )


def test_route_matrix_never_defaults_record_families_to_m03() -> None:
    for data_kind in ("POSTGRESQL_ROWS", "REST_API_ITEMS", "MCP_READ_RESULTS"):
        route = resolve_asset_route(data_kind)
        assert route.target_module == "L2-M02"
        assert route.support_status == "PLANNED_NOT_IMPLEMENTED"
        assert route.reason_code == "L2-M02-INGESTION-ROUTE-NOT-IMPLEMENTED"
    assert resolve_asset_route("FILE_BYTES").target_module == "L2-M03"
    with pytest.raises(ValueError, match="L2-WORKFLOW-NOT-SUPPORTED"):
        resolve_asset_route("UNKNOWN")


def test_snapshot_checksum_ignores_later_policy_change(manifest_event) -> None:
    policy = WorkflowPolicy(
        "default", "1.0", "a" * 64, timedelta(hours=1), timedelta(minutes=5), 3, 100
    )
    snapshot = build_snapshot(
        snapshot_id=UUID(int=1),
        assets=manifest_event.payload.published_assets,
        read_reference=manifest_event.payload.read_reference,
        policy=policy,
        started_at=manifest_event.occurred_at,
    )
    changed = WorkflowPolicy(
        "default", "2.0", "b" * 64, timedelta(hours=2), timedelta(minutes=5), 5, 200
    )
    assert (
        snapshot.checksum
        != build_snapshot(
            snapshot_id=UUID(int=2),
            assets=manifest_event.payload.published_assets,
            read_reference=manifest_event.payload.read_reference,
            policy=changed,
            started_at=manifest_event.occurred_at,
        ).checksum
    )
    assert snapshot.policy_version == "1.0"


def test_full_pipeline_uses_semantic_m07_dependency_and_one_run_gate(manifest_event) -> None:
    policy = WorkflowPolicy(
        "full-v2",
        "2.0",
        "f" * 64,
        timedelta(hours=1),
        timedelta(minutes=5),
        3,
        100,
        enable_m05=True,
        enable_m06=True,
        enable_m07=True,
        enable_m08=True,
        semantic_dependency_profile="M04_AND_M05",
        m07_input_profile="SEMANTIC_TEXT",
        completion_mode="FINAL_PUBLISH",
    )
    snapshot = build_snapshot(
        snapshot_id=UUID(int=99),
        assets=manifest_event.payload.published_assets,
        read_reference=manifest_event.payload.read_reference,
        policy=policy,
        started_at=manifest_event.occurred_at,
    )
    asset_id = manifest_event.payload.published_assets[0].asset_id

    assert snapshot.completion_mode == "FINAL_PUBLISH"
    assert any(
        edge.predecessor == f"{asset_id}:semantics" and edge.successor == f"{asset_id}:embedding"
        for edge in snapshot.edges
    )
    assert [node.node_key for node in snapshot.nodes if node.target_module == "L2-M08"] == [
        "run:quality"
    ]
