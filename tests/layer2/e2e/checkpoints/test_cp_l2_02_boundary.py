# ruff: noqa: ANN001

from datetime import timedelta
from uuid import UUID

from data_platform.layer2.processing_workflow.domain import WorkflowPolicy, build_snapshot


def test_m08_depends_on_all_enabled_post_m04_branches(manifest_event) -> None:
    snapshot = build_snapshot(
        snapshot_id=UUID(int=8),
        assets=manifest_event.payload.published_assets,
        read_reference=manifest_event.payload.read_reference,
        policy=WorkflowPolicy(
            "p", "1.0", "a" * 64, timedelta(hours=1), timedelta(minutes=5), 3, 100
        ),
        started_at=manifest_event.occurred_at,
    )
    gate = next(node.node_key for node in snapshot.nodes if node.target_module == "L2-M08")
    predecessors = {edge.predecessor for edge in snapshot.edges if edge.successor == gate}
    assert len(predecessors) == 3
    assert all(
        any(
            node.node_key == key and node.target_module in {"L2-M05", "L2-M06", "L2-M07"}
            for node in snapshot.nodes
        )
        for key in predecessors
    )
