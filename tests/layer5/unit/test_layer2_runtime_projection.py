from __future__ import annotations

import json
from contextlib import AbstractContextManager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from data_platform.layer2.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer5.management_gateway.layer2_runtime import Layer2ManagementFacade


class FakeStore:
    def __init__(self, runs: list[Any], snapshot: Any, steps: dict[UUID, tuple[Any, ...]]) -> None:
        self.runs = {run.run_id: run for run in runs}
        self.snapshot = snapshot
        self.steps = steps

    def get_run(self, organization_id: str, run_id: UUID) -> Any | None:
        run = self.runs.get(run_id)
        return run if run is not None and run.organization_id == organization_id else None

    def list_lineage(self, organization_id: str, root_run_id: UUID) -> tuple[Any, ...]:
        return tuple(
            run
            for run in self.runs.values()
            if run.organization_id == organization_id and run.root_run_id == root_run_id
        )

    def get_snapshot(self, organization_id: str, snapshot_id: UUID) -> Any | None:
        if organization_id != "org-a" or snapshot_id != self.snapshot.snapshot_id:
            return None
        return self.snapshot

    def get_snapshots(
        self, organization_id: str, snapshot_ids: tuple[UUID, ...]
    ) -> dict[UUID, Any]:
        snapshot = self.get_snapshot(organization_id, self.snapshot.snapshot_id)
        return (
            {self.snapshot.snapshot_id: snapshot}
            if snapshot is not None and self.snapshot.snapshot_id in snapshot_ids
            else {}
        )

    def list_steps(self, organization_id: str, run_id: UUID) -> tuple[Any, ...]:
        return self.steps.get(run_id, ()) if organization_id == "org-a" else ()

    def list_steps_for_runs(
        self, organization_id: str, run_ids: tuple[UUID, ...]
    ) -> dict[UUID, tuple[Any, ...]]:
        return {run_id: self.list_steps(organization_id, run_id) for run_id in run_ids}


class FakeUow(AbstractContextManager[Any]):
    def __init__(self, store: FakeStore) -> None:
        self.store = store

    def __exit__(self, *args: object) -> None:
        return None


class FakeWorkflow:
    def __init__(self, store: FakeStore) -> None:
        self.store = store
        self.uow_factory = lambda: FakeUow(store)

    def read_runs(self, organization_id: str, *, cursor: str | None = None, limit: int = 50) -> Any:
        del cursor
        items = tuple(
            run for run in self.store.runs.values() if run.organization_id == organization_id
        )[:limit]
        return SimpleNamespace(items=items, next_cursor=None)


class FakeLayer1:
    def __init__(self) -> None:
        self.source_calls = 0

    def source(self, source_id: str, organization_id: str) -> dict[str, Any]:
        self.source_calls += 1
        assert source_id == str(UUID(int=20))
        if organization_id != "org-a":
            raise LookupError
        return {
            "display_name": "Kho bán hàng",
            "credential_ref": "must-not-cross-layer2-projection",
            "assets": [
                {
                    "asset_id": "asset-b",
                    "identity": "sales.customers",
                    "technical_metadata": {"path": "sales.customers"},
                    "raw_document": {"secret": "must-not-leak"},
                }
            ],
        }


class FakeCelery:
    pass


def _fixture() -> tuple[Layer2ManagementFacade, UUID, UUID]:
    original_id, replay_id = UUID(int=1), UUID(int=2)
    snapshot_id = UUID(int=10)
    reference = SimpleNamespace(
        source_id=UUID(int=20),
        config_version_id=UUID(int=21),
        manifest_id=UUID(int=22),
        manifest_version=2,
    )
    asset = SimpleNamespace(
        asset_id="asset-b",
        provider_asset_id="sales.customers",
        data_kind="MONGODB_DOCUMENTS",
        mime_type=None,
        provider_version="cluster-time-1",
        checksum=None,
        size=None,
    )
    nodes = (
        SimpleNamespace(
            node_key="asset-b:read",
            asset_id="asset-b",
            target_module="L2-M02",
            operation="INGEST_RECORDS",
            activation_mode="ALWAYS",
        ),
        SimpleNamespace(
            node_key="asset-b:normalize",
            asset_id="asset-b",
            target_module="L2-M04",
            operation="NORMALIZE_DATA",
            activation_mode="ALWAYS",
        ),
        SimpleNamespace(
            node_key="asset-b:entities",
            asset_id="asset-b",
            target_module="L2-M05",
            operation="RESOLVE_ENTITIES",
            activation_mode="CONDITIONAL",
        ),
    )
    snapshot = SimpleNamespace(
        snapshot_id=snapshot_id,
        read_reference=reference,
        assets=(asset,),
        nodes=nodes,
        edges=(
            SimpleNamespace(predecessor="asset-b:read", successor="asset-b:normalize"),
            SimpleNamespace(predecessor="asset-b:normalize", successor="asset-b:entities"),
        ),
        policy_id="default",
        policy_version="1.0",
    )
    now = datetime.now(UTC)
    original = SimpleNamespace(
        run_id=original_id,
        root_run_id=original_id,
        replay_of_run_id=None,
        organization_id="org-a",
        correlation_id=UUID(int=30),
        state="CANCELLED",
        revision=3,
        snapshot_id=snapshot_id,
        snapshot_checksum="1" * 64,
        deadline_at=now + timedelta(hours=1),
    )
    replay = SimpleNamespace(
        **{
            **original.__dict__,
            "run_id": replay_id,
            "replay_of_run_id": original_id,
            "state": "SUCCEEDED",
            "revision": 5,
        }
    )
    raw = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=40),
        artifact_kind="RAW_ENVELOPE_BATCH",
        artifact_version=1,
        checksum_sha256="2" * 64,
    )
    normalized = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=41),
        artifact_kind="NORMALIZATION_BATCH",
        artifact_version=1,
        checksum_sha256="3" * 64,
    )
    resolved = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=42),
        artifact_kind="ENTITY_RESOLUTION_BATCH",
        artifact_version=1,
        checksum_sha256="4" * 64,
    )

    def step(run_id: UUID, suffix: str, state: str, outputs: tuple[Any, ...]) -> Any:
        return SimpleNamespace(
            step_run_id=UUID(int=100 + len(suffix) + run_id.int),
            run_id=run_id,
            node_key=f"asset-b:{suffix}",
            state=state,
            attempt=1,
            fencing_token=1,
            checkpoint_reference_id=None,
            effect_receipt_id=None,
            output_artifacts=outputs,
        )

    replay_steps = (
        step(replay_id, "read", "SUCCEEDED", (raw,)),
        step(replay_id, "normalize", "SUCCEEDED", (normalized,)),
        step(replay_id, "entities", "SUCCEEDED", (resolved,)),
    )
    original_steps = (
        step(original_id, "read", "SUCCEEDED", (raw,)),
        step(original_id, "normalize", "CANCELLED", ()),
        step(original_id, "entities", "CANCELLED", ()),
    )
    store = FakeStore(
        [original, replay],
        snapshot,
        {original_id: original_steps, replay_id: replay_steps},
    )

    def normalization_resolver(request: Any) -> Any:
        assert request.organization_id == "org-a"
        return SimpleNamespace(output_count=37)

    snapshot_projection = SimpleNamespace(
        model_dump=lambda **_: {
            "entity_id": "ent-customer-1",
            "entity_type": "CUSTOMER",
            "snapshot_id": "5" * 64,
            "snapshot_version": 1,
            "member_version_ids": ["6" * 64],
            "policy_checksum": "7" * 64,
            "snapshot_checksum": "8" * 64,
        }
    )

    def entity_reader(request: Any) -> Any:
        assert request.consumer_module == "L5-MANAGEMENT"
        return SimpleNamespace(decisions=(), snapshots=(snapshot_projection,))

    facade = Layer2ManagementFacade(
        FakeWorkflow(store),  # type: ignore[arg-type]
        FakeCelery(),  # type: ignore[arg-type]
        FakeLayer1(),  # type: ignore[arg-type]
        normalization_resolver=normalization_resolver,
        entity_batch_reader=entity_reader,
    )
    return facade, original_id, replay_id


def test_run_projection_groups_replay_lineage_without_deleting_history() -> None:
    facade, original_id, replay_id = _fixture()
    runs, cursor = facade.runs("org-a")

    assert cursor is None
    assert [item["attempt_number"] for item in runs] == [1, 2]
    assert runs[0]["run_id"] == str(original_id)
    assert runs[0]["cancellation_context"] == "REPLAY_SUPERSEDED"
    assert runs[0]["is_historical"] is True
    assert runs[1]["run_id"] == str(replay_id)
    assert runs[1]["is_latest_attempt"] is True
    assert runs[1]["completed_assets"] == 1
    assert runs[1]["failed_assets"] == 0
    assert runs[1]["module_progress"]["L2-M05"] == {"total": 1, "succeeded": 1}
    assert runs[0]["completed_assets"] == 0
    assert runs[0]["failed_assets"] == 1
    assert facade._layer1.source_calls == 1


def test_asset_step_artifact_projection_is_related_deterministic_and_safe() -> None:
    facade, _, replay_id = _fixture()
    assets = facade.assets("org-a", str(replay_id))
    steps = facade.steps("org-a", str(replay_id))
    outputs = facade.outputs("org-a", str(replay_id))

    assert assets[0]["display_name"] == "sales.customers"
    assert assets[0]["mime_type"] is None
    assert [item["module_owner"] for item in steps] == ["L2-M02", "L2-M04", "L2-M05"]
    assert outputs[1]["upstream_artifact_ids"] == [str(UUID(int=40))]
    assert outputs[1]["item_count"] == 37
    assert outputs[2]["upstream_artifact_ids"] == [str(UUID(int=41))]
    serialized = json.dumps({"assets": assets, "steps": steps, "outputs": outputs})
    assert "must-not-leak" not in serialized
    assert "credential" not in serialized


def test_run_collections_are_cursor_paginated_and_steps_are_lightweight() -> None:
    facade, _, replay_id = _fixture()

    first, cursor = facade.step_page(
        "org-a", str(replay_id), cursor=None, limit=2, module=None, state=None, asset_id=None
    )
    second, final_cursor = facade.step_page(
        "org-a", str(replay_id), cursor=cursor, limit=2, module=None, state=None, asset_id=None
    )

    assert len(first) == 2
    assert cursor == "2"
    assert all(step["outputs"] == [] and step["output_count"] == 1 for step in first)
    assert len(second) == 1
    assert final_cursor is None

    filtered, _ = facade.output_page(
        "org-a",
        str(replay_id),
        cursor=None,
        limit=10,
        module="L2-M05",
        asset_id="asset-b",
    )
    assert [item["module_owner"] for item in filtered] == ["L2-M05"]


def test_entities_use_real_public_m05_snapshots_without_synthetic_decisions() -> None:
    facade, _, _ = _fixture()
    entities = facade.entities("org-a")

    assert entities == [
        {
            **entities[0],
            "projection_kind": "CANONICAL_ENTITY",
            "entity_id": "ent-customer-1",
            "decision_zone": None,
        }
    ]
    assert "UNAVAILABLE" not in json.dumps(entities)


def test_delete_process_cleans_normalization_observations_for_entire_lineage() -> None:
    facade, original_id, replay_id = _fixture()
    deleted: list[tuple[str, tuple[str, ...]]] = []

    class Registry:
        @staticmethod
        def delete_observations(
            organization_id: str, run_ids: tuple[str, ...]
        ) -> int:
            deleted.append((organization_id, run_ids))
            return 7

    facade._policy_registry = Registry()
    facade._workflow.delete_process = lambda organization_id, run_id: (original_id, 2)

    result = facade.delete_process("org-a", str(replay_id), "operator")

    assert deleted == [("org-a", (str(original_id), str(replay_id)))]
    assert result["deleted_attempts"] == 2
    assert result["deleted_normalization_observations"] == 7


def test_tenant_scope_returns_no_cross_organization_runs() -> None:
    facade, _, _ = _fixture()
    runs, _ = facade.runs("org-b")
    assert runs == []
