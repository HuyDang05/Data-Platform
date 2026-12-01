# ruff: noqa: ANN001

from datetime import timedelta
from time import perf_counter

from data_platform.layer2_processing.m01_processing_workflow.application.models import Page
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    WorkflowPolicy,
    build_snapshot,
)


def test_projection_page_is_bounded_to_200(workflow_composition) -> None:
    observed = workflow_composition.read_runs("org", limit=1000)
    assert isinstance(observed, Page)
    assert len(observed.items) <= 200


def test_thousand_asset_snapshot_completes_within_five_seconds(manifest_event) -> None:
    template = manifest_event.payload.published_assets[0]
    assets = tuple(
        template.model_copy(
            update={
                "asset_id": f"asset-{index:04d}",
                "provider_asset_id": f"collection-{index:04d}",
            }
        )
        for index in range(1000)
    )
    policy = WorkflowPolicy(
        "performance",
        "1.0",
        "a" * 64,
        timedelta(hours=1),
        timedelta(minutes=5),
        3,
        7000,
    )
    started = perf_counter()
    snapshot = build_snapshot(
        snapshot_id=manifest_event.event_id,
        assets=assets,
        read_reference=manifest_event.payload.read_reference,
        policy=policy,
        started_at=manifest_event.occurred_at,
    )
    elapsed = perf_counter() - started
    assert len(snapshot.nodes) == 5000
    assert elapsed < 5.0
