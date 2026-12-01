"""Composition state, run projections and capability reads."""

from __future__ import annotations

import threading
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager, suppress
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

from celery import Celery

from data_platform.layer2_processing.artifact_store.composition import PublicationRuntime
from data_platform.layer2_processing.m01_processing_workflow.composition import (
    ProcessingWorkflowComposition,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchResolveRequestV1,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    EntityResolutionBatchReadRequestV1,
)
from data_platform.layer5_management.m01_management_gateway.caching.derived_cache import (
    DerivedCache,
)
from data_platform.layer5_management.m01_management_gateway.caching.read_cache import (
    SingleFlightTtlCache,
)
from data_platform.layer5_management.m01_management_gateway.caching.run_read_cache import (
    BoundedMap,
    RunReadCache,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayService,
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline import semantic_profiles
from data_platform.layer5_management.m01_management_gateway.pipeline.entity_explorer import (
    EntityExplorer,
    ExplorerSources,
)

from .common import (
    FAILED_STEP_STATES,
    PROGRESS_MODULES,
    QUEUED_STEP_STATES,
    RUNNING_STEP_STATES,
    _timing_from_stamp,
)


class Layer2FacadeBase:
    """Composition state, run projections and capability reads."""

    _M05_ACTIVE_STATES = frozenset({"RUNNING"})

    _M05_QUEUED_STATES = frozenset({"READY", "DISPATCHED", "RETRY_WAIT", "REWORK_REQUIRED"})

    _M05_FAILED_STATES = frozenset({"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"})

    _M05_TOTALS = (
        ("members", "members"),
        ("entities", "entity_heads"),
        ("candidates", "candidates"),
        ("decisions", "decisions"),
        ("review_requirements", "review_requirements"),
        ("relations", "relations"),
    )

    def _explorer_sources(self, organization_id: str) -> ExplorerSources:  # pragma: no cover
        raise NotImplementedError

    def __init__(
        self,
        workflow: ProcessingWorkflowComposition,
        celery: Celery,
        layer1_gateway: GatewayService,
        *,
        runtime_status: dict[str, str] | None = None,
        runtime_readiness: dict[str, Any] | None = None,
        dispatch_run: Callable[[str, UUID], None] | None = None,
        normalization_resolver: Callable[[NormalizationBatchResolveRequestV1], Any] | None = None,
        normalized_page_reader: (
            Callable[[NormalizationBatchReadRequestV1], NormalizationBatchPageV1] | None
        ) = None,
        upstream_source: Any | None = None,
        entity_batch_reader: Callable[[EntityResolutionBatchReadRequestV1], Any] | None = None,
        policy_registry: Any | None = None,
        resolution_policy_registry: Any | None = None,
        resolution_runtime: Any | None = None,
        publication_runtime: PublicationRuntime | None = None,
        environment_profile: str = "development",
        m07_reader: Any | None = None,
        semantic_runtime: Any | None = None,
        semantic_registry: Any | None = None,
        semantic_model: dict[str, Any] | None = None,
        explorer_cache_root: Path | None = None,
        chunking_runtime: Any | None = None,
        quality_runtime: Any | None = None,
        runs_cache_ttl_seconds: float = 0.0,
        source_cache_ttl_seconds: float = 0.0,
        read_stale_seconds: float = 0.0,
        derived_cache_root: Path | None = None,
    ) -> None:
        self._workflow = workflow
        # Concurrent screens derive overview/readiness/runs from the same ~8 MB run projection;
        # 0 (default) disables sharing, the composition root enables a few seconds.
        # Immutable snapshots and revision-checked steps for read projections (never commands).
        self._run_cache = RunReadCache()
        # Source display names/assets are looked up by every run view; share them briefly.
        self._source_cache: SingleFlightTtlCache[dict[str, Any]] = SingleFlightTtlCache(
            source_cache_ttl_seconds
        )
        # M06/M07/M08 readiness and progress all start from the same per-run step states.
        self._m06_cache: SingleFlightTtlCache[list[dict[str, Any]]] = SingleFlightTtlCache(
            runs_cache_ttl_seconds,
            stale_seconds=read_stale_seconds,
            copier=lambda entries: [dict(entry) for entry in entries],
        )
        # Whole read views (see ``_SHARED_READS``): screens poll them every few seconds.
        self._reads: SingleFlightTtlCache[Any] = SingleFlightTtlCache(
            runs_cache_ttl_seconds, stale_seconds=read_stale_seconds
        )
        # Summaries of immutable objects survive API restarts (local disk, metadata only).
        self._derived = DerivedCache(derived_cache_root)
        # Sealed M04 batch references never change.
        self._normalization_references = BoundedMap(8192)
        self._semantic_heads_lock = threading.Lock()
        self._semantic_index_lock = threading.Lock()
        # Index columns derived from immutable artifact bodies, for heads written without them.
        self._semantic_head_columns: dict[str, tuple[Any, Any, str]] = {}
        self._runs_cache: SingleFlightTtlCache[tuple[list[dict[str, Any]], str | None]] = (
            SingleFlightTtlCache(runs_cache_ttl_seconds, stale_seconds=read_stale_seconds)
        )
        self._celery = celery
        self._layer1 = layer1_gateway
        self._runtime_status = runtime_status or {
            "L2-M01": "AVAILABLE",
            "L2-M02": "NOT_CONFIGURED",
            "L2-M03": "NOT_CONFIGURED",
            "L2-M04": "NOT_CONFIGURED",
            "L2-M05": "NOT_CONFIGURED",
            "L2-M06": "NOT_CONFIGURED",
            "L2-M07": "NOT_CONFIGURED",
            "L2-M08": "NOT_CONFIGURED",
        }
        self._runtime_readiness = runtime_readiness or {}
        self._dispatch_run = dispatch_run
        self._normalization_resolver = normalization_resolver
        self._normalized_page_reader = normalized_page_reader
        self._upstream_source = upstream_source
        self._normalized_summaries: dict[tuple[str, str, str], dict[str, Any]] = {}
        self._entity_batch_reader = entity_batch_reader
        self._policy_registry = policy_registry
        self._resolution_policy_registry = resolution_policy_registry
        self._resolution_runtime = resolution_runtime
        self._m05_workloads: dict[str, int] = {}
        self._explorer = (
            EntityExplorer(
                resolution_runtime, self._explorer_sources, cache_root=explorer_cache_root
            )
            if resolution_runtime is not None
            else None
        )
        self._semantic_runtime = semantic_runtime
        self._semantic_registry = semantic_registry
        self._semantic_model = dict(semantic_model or {"status": "DISABLED", "mode": "RULE_ONLY"})
        self._semantic_heads: dict[str, tuple[int, list[dict[str, Any]]]] = {}
        self._m05_asset_names: dict[str, dict[str, dict[str, str]]] = {}
        self._semantic_index: dict[str, semantic_profiles.HeadIndex] = {}
        self._semantic_files: dict[str, tuple[tuple[str, ...], dict[str, str], dict[str, str]]] = {}
        self._m05_observations: dict[str, tuple[datetime, int, int]] = {}
        self._publication = publication_runtime
        self._environment_profile = environment_profile
        self._m07_reader = m07_reader
        self._chunking = chunking_runtime
        self._quality = quality_runtime

    def m07_chunk_metadata(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        chunk = self._m07_reader.read_chunk(request)
        data = cast(dict[str, Any], chunk.model_dump(mode="json", exclude={"text"}))
        data.pop("vector", None)
        return data

    def m07_citation_metadata(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        return cast(
            dict[str, Any], self._m07_reader.resolve_citation(request).model_dump(mode="json")
        )

    def m07_embedding_status(self, request: Any) -> dict[str, Any]:
        if self._m07_reader is None:
            raise GatewayUnavailable("L2_M07_RUNTIME_UNAVAILABLE", "M07 reader unavailable", 503)
        descriptor = self._m07_reader.read_embedding_descriptor(request)
        return cast(
            dict[str, Any],
            descriptor.model_dump(
                mode="json", exclude={"vector_ref", "row_checksum", "vector_checksum"}
            ),
        )

    def capability_snapshot(self) -> dict[str, dict[str, Any]]:
        """Expose code/configuration/worker readiness without private owner state."""
        modules = {f"L2-M{number:02d}" for number in range(1, 9)}
        result: dict[str, dict[str, Any]] = {}
        for module in sorted(modules):
            state = self._runtime_status.get(module, "NOT_REGISTERED")
            readiness = self._runtime_readiness.get(module)
            configured = bool(getattr(readiness, "ready", state in {"AVAILABLE", "READY"}))
            result[module] = {
                "implemented": True,
                "enabled": state != "DISABLED",
                "configured": configured,
                "worker_ready": state in {"AVAILABLE", "READY"},
                "state": state,
                "blocking_reason": getattr(readiness, "reason", None),
                "required_action": getattr(readiness, "action", None),
            }
        return result

    def platform_health(self, organization_id: str) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        snapshot = self._publication.operations.snapshot(organization_id, self._environment_profile)
        snapshot["latest_backup"] = self._publication.catalog.latest_backup(organization_id)
        snapshot["module_runtime_status"] = dict(self._runtime_status)
        snapshot["module_runtime_readiness"] = {
            module: {
                "state": readiness.state,
                "reason": readiness.reason,
                "action": readiness.action,
            }
            for module, readiness in self._runtime_readiness.items()
        }
        return snapshot

    def publication_artifacts(
        self, organization_id: str, *, limit: int = 100
    ) -> list[dict[str, Any]]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        return [
            item.model_dump(mode="json")
            for item in self._publication.catalog.list(organization_id, limit=min(limit, 200))
        ]

    def reconcile_publication(
        self,
        organization_id: str,
        *,
        dry_run: bool,
        limit: int = 200,
        actor_id: str = "system",
        idempotency_key: str = "dry-run",
    ) -> list[dict[str, Any]]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        result = list(
            self._publication.operations.reconcile(
                organization_id, dry_run=dry_run, limit=max(1, min(limit, 200))
            )
        )
        if not dry_run:
            self._publication.catalog.record_operation(
                organization_id,
                idempotency_key,
                actor_id,
                "RECONCILIATION_RECORD",
                {"anomaly_count": len(result)},
            )
        return result

    def create_publication_backup(
        self, organization_id: str, *, actor_id: str, idempotency_key: str
    ) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        result = self._publication.backups.create_manifest(organization_id)
        self._publication.catalog.record_operation(
            organization_id, idempotency_key, actor_id, "BACKUP_MANIFEST_CREATE", result
        )
        return result

    def run_restore_drill(
        self,
        organization_id: str,
        backup_id: str,
        *,
        actor_id: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        if self._publication is None:
            raise GatewayUnavailable(
                "L2_PUBLICATION_RUNTIME_UNAVAILABLE", "publication runtime unavailable"
            )
        try:
            result = self._publication.backups.restore_drill(organization_id, backup_id)
            self._publication.catalog.record_operation(
                organization_id, idempotency_key, actor_id, "RESTORE_DRILL", result
            )
            return result
        except ValueError as error:
            raise GatewayUnavailable("L2_RESTORE_DRILL_FAILED", str(error), 422) from error

    @staticmethod
    def _safe_projection(value: Any) -> dict[str, Any]:
        if isinstance(value, dict):
            return value
        if hasattr(value, "model_dump"):
            return cast(dict[str, Any], value.model_dump(mode="json"))
        raise GatewayUnavailable(
            "L2_M05_PROJECTION_INVALID", "entity-resolution projection is invalid", 500
        )

    def overview(self, organization_id: str) -> dict[str, Any]:
        runs, _ = self.runs(organization_id, limit=200)
        current = [item for item in runs if item["is_latest_attempt"]]
        states = [str(item["state"]) for item in current]
        current_outputs = [item for item in current if item["state"] == "SUCCEEDED"]
        quarantined_assets = sum(int(item["quarantined_asset_count"]) for item in current)
        attention = [
            {
                "kind": "FAILED_RUN",
                "run_id": item["run_id"],
                "source_display_name": item["source_display_name"],
                "message": "Attempt hiện hành đã kết thúc do lỗi.",
            }
            for item in current
            if item["state"] == "FAILED"
        ]
        if quarantined_assets:
            attention.append(
                {
                    "kind": "QUARANTINED_ASSET",
                    "count": quarantined_assets,
                    "message": "Có nhánh asset đã được cách ly an toàn.",
                }
            )
        return {
            "total_runs": len(current),
            "total_attempts": len(runs),
            "running_runs": sum(state in {"PLANNED", "RUNNING"} for state in states),
            "failed_runs": states.count("FAILED"),
            "completed_m01_m05_runs": states.count("SUCCEEDED"),
            "processed_assets": sum(int(item["asset_count"]) for item in current_outputs),
            "normalized_outputs": sum(int(item["normalized_outputs"]) for item in current_outputs),
            "entity_outputs": sum(int(item["entity_outputs"]) for item in current_outputs),
            "needs_review": sum(int(item["needs_review"]) for item in current_outputs),
            "quarantined_assets": quarantined_assets,
            "attention": attention,
            "runtime": self._runtime_status,
            "completion_label": "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05",
        }

    def invalidate_reads(self) -> None:
        """Forget every shared read view: called after any management command."""
        self._runs_cache.invalidate()
        self._m06_cache.invalidate()
        self._reads.invalidate()
        self._source_cache.invalidate()

    @contextmanager
    def _read_uow(self) -> Iterator[Any]:
        """Unit of work for read projections: same store with revision-checked caching.

        Keep the block short and call no other layer inside it: Layer 1, M04 and Layer 5 share
        one connection pool, so holding a connection while asking for a second one deadlocks it.
        """
        with self._workflow.uow_factory() as uow:
            yield SimpleNamespace(store=self._run_cache.reader(uow.store))

    def _run_states(
        self, organization_id: str, run_ids: Sequence[UUID]
    ) -> list[tuple[Any, Any, tuple[Any, ...]]]:
        """``(run, snapshot, steps)`` of several runs, read in one short unit of work."""
        ids = tuple(run_ids)
        with self._read_uow() as uow:
            prime = getattr(uow.store, "prime", None)
            if callable(prime):
                prime(organization_id, ids)
            runs = [
                run
                for run in (uow.store.get_run(organization_id, run_id) for run_id in ids)
                if run is not None
            ]
            states = []
            for run in runs:
                snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
                if snapshot is not None:
                    steps = tuple(uow.store.list_steps(organization_id, run.run_id))
                    states.append((run, snapshot, steps))
        return states

    def runs(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[dict[str, Any]], str | None]:
        return self._runs_cache.get_or_compute(
            (organization_id, cursor, limit),
            lambda: self._runs_uncached(organization_id, cursor=cursor, limit=limit),
        )

    def _runs_uncached(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[dict[str, Any]], str | None]:
        page = self._workflow.read_runs(organization_id, cursor=cursor, limit=limit)
        runs: tuple[Any, ...] = tuple(page.items)
        if not runs:
            return [], page.next_cursor
        return self._annotate_lineages(self._project_runs(organization_id, runs)), page.next_cursor

    def _project_runs(self, organization_id: str, runs: Sequence[Any]) -> list[dict[str, Any]]:
        """Read workflow rows, release the connection, then add Layer 1 source names."""
        run_ids = tuple(run.run_id for run in runs)
        with self._read_uow() as uow:
            snapshots = uow.store.get_snapshots(
                organization_id, tuple({run.snapshot_id for run in runs})
            )
            steps_by_run = uow.store.list_steps_for_runs(organization_id, run_ids)
            read_stamps = getattr(uow.store, "run_timestamps", None)
            stamps = read_stamps(organization_id, run_ids) if callable(read_stamps) else {}
        source_ids = {
            str(snapshot.read_reference.source_id)
            for snapshot in snapshots.values()
            if snapshot.read_reference
        }
        sources = {
            source_id: self._source_projection(organization_id, source_id)
            for source_id in source_ids
        }
        return [
            self._run_projection(
                organization_id,
                run,
                snapshot=snapshots.get(run.snapshot_id),
                steps=steps_by_run.get(run.run_id, ()),
                timing=_timing_from_stamp(stamps.get(run.run_id), run),
                sources=sources,
            )
            for run in runs
        ]

    @staticmethod
    def _pipeline_order(module_owner: str) -> int:
        return {
            "L2-M02": 10,
            "L2-M03": 10,
            "L2-M04": 20,
            "L2-M05": 30,
            "L2-M06": 40,
            "L2-M07": 50,
            "L2-M08": 60,
        }.get(module_owner, 99)

    def _source_projection(self, organization_id: str, source_id: str | None) -> dict[str, Any]:
        if not source_id:
            return {}
        # Failures are not cached: the computation raises and the view degrades to no name.
        with suppress(Exception):
            return self._source_cache.get_or_compute(
                (organization_id, source_id),
                lambda: self._layer1.source(source_id, organization_id),
            )
        return {}

    def _asset_context(self, organization_id: str, snapshot: Any) -> dict[str, dict[str, str]]:
        source = self._source_projection(organization_id, str(snapshot.read_reference.source_id))
        source_assets = {
            str(item.get("asset_id")): item
            for item in source.get("assets", [])
            if isinstance(item, dict) and item.get("asset_id")
        }
        result: dict[str, dict[str, str]] = {}
        for asset in snapshot.assets:
            published = source_assets.get(asset.asset_id, {})
            metadata = published.get("technical_metadata", {})
            if not isinstance(metadata, dict):
                metadata = {}
            display_name = next(
                (
                    str(value)
                    for value in (
                        published.get("display_name"),
                        published.get("name"),
                        metadata.get("name"),
                        metadata.get("path"),
                        published.get("identity"),
                        asset.provider_asset_id,
                    )
                    if value
                ),
                asset.asset_id,
            )
            result[asset.asset_id] = {
                "display_name": display_name,
                "safe_provider_path": str(metadata.get("path") or asset.provider_asset_id),
                "source_display_name": str(
                    source.get("display_name") or snapshot.read_reference.source_id
                ),
            }
        # Run-level nodes (the M08 quality gate) belong to no single asset.
        result[""] = {
            "display_name": "Toàn bộ run (kiểm định M08)",
            "safe_provider_path": "",
            "source_display_name": str(
                source.get("display_name") or snapshot.read_reference.source_id
            ),
        }
        return result

    @staticmethod
    def _annotate_lineages(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for item in items:
            grouped[str(item["root_run_id"])].append(item)
        annotated: list[dict[str, Any]] = []
        for lineage in grouped.values():
            by_parent: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
            for item in lineage:
                by_parent[item.get("replay_of_run_id")].append(item)
            ordered: list[dict[str, Any]] = []
            pending = sorted(by_parent.get(None, []), key=lambda item: str(item["run_id"]))
            while pending:
                current = pending.pop(0)
                if current in ordered:
                    continue
                ordered.append(current)
                pending[0:0] = sorted(
                    by_parent.get(str(current["run_id"]), []),
                    key=lambda item: str(item["run_id"]),
                )
            ordered.extend(item for item in lineage if item not in ordered)
            referenced = {
                str(item["replay_of_run_id"]) for item in lineage if item.get("replay_of_run_id")
            }
            leaves = [item for item in ordered if str(item["run_id"]) not in referenced]
            latest = leaves[-1] if leaves else ordered[-1]
            for index, item in enumerate(ordered, start=1):
                is_latest = item is latest
                annotated.append(
                    {
                        **item,
                        "attempt_number": index,
                        "attempt_count": len(ordered),
                        "is_latest_attempt": is_latest,
                        "is_historical": not is_latest,
                        "latest_run_id": latest["run_id"],
                        "latest_state": latest["state"],
                        "partial_output_count": int(item["normalized_outputs"])
                        + int(item["entity_outputs"]),
                        "cancellation_context": (
                            "REPLAY_SUPERSEDED"
                            if item["state"] == "CANCELLED" and str(item["run_id"]) in referenced
                            else None
                        ),
                    }
                )
        return sorted(
            annotated,
            key=lambda item: (
                str(item.get("source_display_name") or "").casefold(),
                int(item.get("manifest_version") or 0),
                str(item["root_run_id"]),
                int(item["attempt_number"]),
            ),
        )

    @staticmethod
    def _module_progress(
        module: str, nodes: dict[str, Any], steps: Sequence[Any]
    ) -> dict[str, int]:
        """Step counts of one module over the whole run (the console never pages steps for this).

        ``running`` means a worker executes the step; ``queued`` means it waits for a worker
        (READY/DISPATCHED/RETRY_WAIT); ``manual`` counts steps opened by a MANUAL gate.
        """
        own = [
            (nodes[step.node_key], step)
            for step in steps
            if step.node_key in nodes and nodes[step.node_key].target_module == module
        ]
        states = [step.state for _node, step in own]
        return {
            "total": sum(node.target_module == module for node in nodes.values()),
            "succeeded": states.count("SUCCEEDED"),
            "running": sum(state in RUNNING_STEP_STATES for state in states),
            "queued": sum(state in QUEUED_STEP_STATES for state in states),
            "failed": sum(state in FAILED_STEP_STATES for state in states),
            "skipped": sum(state in {"SKIPPED", "CANCELLED"} for state in states),
            "manual": sum(node.activation_mode == "MANUAL" for node, _step in own),
        }

    def _run_projection(
        self,
        organization_id: str,
        run: Any,
        *,
        snapshot: Any | None,
        steps: Sequence[Any],
        timing: dict[str, Any],
        sources: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        """Pure projection of already loaded rows (no database access)."""
        counts = {
            state: sum(step.state == state for step in steps)
            for state in {
                "PENDING",
                "READY",
                "DISPATCHED",
                "RUNNING",
                "RETRY_WAIT",
                "SUCCEEDED",
                "FAILED",
                "SKIPPED",
                "CANCELLED",
                "QUARANTINED",
                "BLOCKED",
            }
        }
        nodes = {} if snapshot is None else {node.node_key: node for node in snapshot.nodes}
        quarantined_asset_count = len(
            {
                nodes[step.node_key].asset_id
                for step in steps
                if step.state == "QUARANTINED" and step.node_key in nodes
            }
        )
        normalized = sum(
            len(step.output_artifacts)
            for step in steps
            if nodes.get(step.node_key) and nodes[step.node_key].target_module == "L2-M04"
        )
        entities = sum(
            len(step.output_artifacts)
            for step in steps
            if nodes.get(step.node_key) and nodes[step.node_key].target_module == "L2-M05"
        )
        step_by_node = {step.node_key: step for step in steps}
        module_progress = {
            module: self._module_progress(module, nodes, steps) for module in PROGRESS_MODULES
        }
        terminal_failure_states = {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"}
        final_states: list[str] = []
        if snapshot is not None:
            for asset in snapshot.assets:
                asset_nodes = sorted(
                    (node for node in snapshot.nodes if node.asset_id == asset.asset_id),
                    key=lambda node: self._pipeline_order(node.target_module),
                )
                meaningful = [
                    node
                    for node in asset_nodes
                    if node.target_module in {"L2-M02", "L2-M03", "L2-M04", "L2-M05"}
                    and step_by_node[node.node_key].state != "SKIPPED"
                ]
                if meaningful:
                    final_states.append(step_by_node[meaningful[-1].node_key].state)
        completed_assets = sum(state == "SUCCEEDED" for state in final_states)
        failed_assets = sum(state in terminal_failure_states for state in final_states)
        m04_steps = [
            step
            for step in steps
            if step.node_key in nodes and nodes[step.node_key].target_module == "L2-M04"
        ]
        manual_m05_steps = [
            step
            for step in steps
            if step.node_key in nodes
            and nodes[step.node_key].target_module == "L2-M05"
            and nodes[step.node_key].activation_mode == "MANUAL"
        ]
        ready_for_entity_resolution = (
            bool(m04_steps)
            and bool(manual_m05_steps)
            and all(step.state == "SUCCEEDED" for step in m04_steps)
            and all(step.state == "PENDING" for step in manual_m05_steps)
        )
        reference = None if snapshot is None else snapshot.read_reference
        source_id = str(reference.source_id) if reference else None
        source = sources.get(source_id, {}) if source_id else {}
        return {
            "run_id": str(run.run_id),
            "root_run_id": str(run.root_run_id),
            "replay_of_run_id": str(run.replay_of_run_id) if run.replay_of_run_id else None,
            "organization_id": run.organization_id,
            "correlation_id": str(run.correlation_id),
            "state": run.state,
            "completion_label": (
                "M04 hoàn tất — sẵn sàng chọn cohort để chạy Entity Resolution"
                if ready_for_entity_resolution
                else (
                    f"Ho\u00e0n th\u00e0nh M01\u2013M05 v\u1edbi "
                    f"{quarantined_asset_count} asset \u0111\u01b0\u1ee3c c\u00e1ch ly"
                    if quarantined_asset_count
                    else "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05"
                )
                if run.state == "SUCCEEDED"
                else None
            ),
            "workflow_phase": (
                "READY_FOR_ENTITY_RESOLUTION"
                if ready_for_entity_resolution
                else "ENTITY_RESOLUTION"
                if manual_m05_steps and any(step.state != "PENDING" for step in manual_m05_steps)
                else "SOURCE_PROCESSING"
            ),
            "revision": run.revision,
            "source_id": source_id,
            "source_display_name": source.get("display_name") if source else None,
            "config_version_id": str(reference.config_version_id) if reference else None,
            "manifest_id": str(reference.manifest_id) if reference else None,
            "manifest_version": reference.manifest_version if reference else None,
            "policy_id": snapshot.policy_id if snapshot else None,
            "policy_version": snapshot.policy_version if snapshot else None,
            "snapshot_checksum": run.snapshot_checksum,
            "deadline_at": run.deadline_at.isoformat(),
            **timing,
            "step_counts": counts,
            "current_modules": sorted(
                {
                    nodes[step.node_key].target_module
                    for step in steps
                    if step.state in {"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"}
                    and step.node_key in nodes
                }
            ),
            "asset_count": len(snapshot.assets) if snapshot else 0,
            "quarantined_asset_count": quarantined_asset_count,
            "normalized_outputs": normalized,
            "entity_outputs": entities,
            "completed_assets": completed_assets,
            "failed_assets": failed_assets,
            "in_progress_assets": max(0, len(final_states) - completed_assets - failed_assets),
            "module_progress": module_progress,
            "needs_review": 0,
        }
