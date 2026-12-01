"""Processing runs, steps, assets, outputs and run controls."""

from __future__ import annotations

from collections import defaultdict
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    WorkflowControlCommandV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_capabilities import (
    REASON_MESSAGES_VI,
)

from .common import (
    _TERMINAL_STEP_STATES,
    CONSUME_MANIFEST_TASK,
    M01_QUEUE,
    _invalidates_run_projection,
)
from .semantic import SemanticViews


class RunViews(SemanticViews):
    """Processing runs, steps, assets, outputs and run controls."""

    def run(self, organization_id: str, run_id: str) -> dict[str, Any]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            lineage_runs = uow.store.list_lineage(organization_id, run.root_run_id)
        lineage = self._annotate_lineages(self._project_runs(organization_id, lineage_runs))
        return next(item for item in lineage if item["run_id"] == run_id)

    def steps(
        self,
        organization_id: str,
        run_id: str,
        *,
        include_outputs: bool = True,
    ) -> list[dict[str, Any]]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            steps = uow.store.list_steps(organization_id, run.run_id)
            read_stamps = getattr(uow.store, "step_timestamps", None)
            stamps: dict[Any, Any] = (
                read_stamps(organization_id, run.run_id) if callable(read_stamps) else {}
            )
        nodes = {node.node_key: node for node in snapshot.nodes}
        step_by_node = {step.node_key: step for step in steps}
        if include_outputs:
            self._prime_normalization_references(
                organization_id,
                [artifact for step in steps for artifact in step.output_artifacts],
            )
        predecessors: dict[str, list[str]] = defaultdict(list)
        for edge in snapshot.edges:
            predecessors[edge.successor].append(edge.predecessor)
        asset_context = self._asset_context(organization_id, snapshot)
        projected: list[dict[str, Any]] = []
        for step in steps:
            node = nodes[step.node_key]
            updated_at = stamps.get(step.step_run_id)
            upstream = [
                artifact
                for predecessor in predecessors.get(step.node_key, [])
                for artifact in step_by_node[predecessor].output_artifacts
            ]
            outputs = (
                [
                    self._artifact_projection(
                        organization_id,
                        artifact,
                        run_id=str(run.run_id),
                        manifest_id=str(snapshot.read_reference.manifest_id),
                        manifest_version=snapshot.read_reference.manifest_version,
                        asset_id=node.asset_id,
                        asset_display_name=asset_context[node.asset_id]["display_name"],
                        module_owner=node.target_module,
                        step_run_id=str(step.step_run_id),
                        upstream=upstream,
                    )
                    for artifact in step.output_artifacts
                ]
                if include_outputs
                else []
            )
            projected.append(
                {
                    "step_run_id": str(step.step_run_id),
                    "node_key": step.node_key,
                    "asset_id": node.asset_id,
                    "asset_display_name": asset_context[node.asset_id]["display_name"],
                    "module_owner": node.target_module,
                    "operation": node.operation,
                    "activation_mode": node.activation_mode,
                    "pipeline_order": self._pipeline_order(node.target_module),
                    "state": step.state,
                    "attempt": step.attempt,
                    "fencing_token": step.fencing_token,
                    "checkpoint_reference_id": (
                        str(step.checkpoint_reference_id) if step.checkpoint_reference_id else None
                    ),
                    "effect_receipt_id": step.effect_receipt_id,
                    "output_count": len(step.output_artifacts),
                    "outputs": outputs,
                    "dependency_node_keys": sorted(predecessors.get(step.node_key, [])),
                    "safe_error_code": getattr(step, "terminal_reason_code", None),
                    "safe_error_message": REASON_MESSAGES_VI.get(
                        str(getattr(step, "terminal_reason_code", "")),
                        getattr(step, "terminal_reason_code", None),
                    ),
                    "blocked_by_step_run_id": (
                        str(getattr(step, "blocked_by_step_run_id", None))
                        if getattr(step, "blocked_by_step_run_id", None)
                        else None
                    ),
                    # M01 persists only the last transition time of a step: no start.
                    "started_at": None,
                    "updated_at": updated_at.isoformat() if updated_at else None,
                    "finished_at": (
                        updated_at.isoformat()
                        if updated_at and step.state in _TERMINAL_STEP_STATES
                        else None
                    ),
                    "duration_seconds": None,
                }
            )
        return sorted(
            projected,
            key=lambda item: (
                str(item["asset_display_name"]).casefold(),
                int(item["pipeline_order"]),
                str(item["node_key"]),
            ),
        )

    @staticmethod
    def _cursor_page(
        items: list[dict[str, Any]], *, cursor: str | None, limit: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        try:
            offset = int(cursor) if cursor is not None else 0
        except ValueError as error:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422) from error
        if offset < 0:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        page = items[offset : offset + limit]
        next_offset = offset + len(page)
        return page, str(next_offset) if next_offset < len(items) else None

    def step_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        module: str | None = None,
        state: str | None = None,
        asset_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        items = self.steps(organization_id, run_id, include_outputs=False)
        filtered = [
            item
            for item in items
            if (module is None or item["module_owner"] == module)
            and (state is None or item["state"] == state)
            and (asset_id is None or item["asset_id"] == asset_id)
        ]
        return self._cursor_page(filtered, cursor=cursor, limit=limit)

    def asset_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        state: str | None = None,
        module: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        items = self.assets(organization_id, run_id)
        filtered = [
            item
            for item in items
            if (state is None or item["branch_status"] == state)
            and (
                module is None
                or module in item["step_states"]
                or item["current_or_failed_module"] == module
            )
        ]
        return self._cursor_page(filtered, cursor=cursor, limit=limit)

    def output_page(
        self,
        organization_id: str,
        run_id: str,
        *,
        cursor: str | None,
        limit: int,
        module: str | None = None,
        asset_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str | None]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            nodes = {node.node_key: node for node in snapshot.nodes}
            steps = uow.store.list_steps(organization_id, run.run_id)
            step_by_node = {step.node_key: step for step in steps}
            predecessors: dict[str, list[str]] = defaultdict(list)
            for edge in snapshot.edges:
                predecessors[edge.successor].append(edge.predecessor)
            lineage = uow.store.list_lineage(organization_id, run.root_run_id)
        asset_context = self._asset_context(organization_id, snapshot)
        candidates = [
            (step, nodes[step.node_key], artifact)
            for step in steps
            if step.node_key in nodes
            for artifact in step.output_artifacts
            if (module is None or nodes[step.node_key].target_module == module)
            and (asset_id is None or nodes[step.node_key].asset_id == asset_id)
        ]
        candidates.sort(
            key=lambda item: (
                asset_context[item[1].asset_id]["display_name"].casefold(),
                self._pipeline_order(item[1].target_module),
                str(item[2].artifact_id),
            )
        )
        try:
            offset = int(cursor) if cursor is not None else 0
        except ValueError as error:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422) from error
        if offset < 0:
            raise GatewayUnavailable("MANAGEMENT_CURSOR_INVALID", "invalid cursor", 422)
        selected = candidates[offset : offset + limit]
        is_current = not any(item.replay_of_run_id == run.run_id for item in lineage)
        self._prime_normalization_references(
            organization_id, [artifact for _, _, artifact in selected]
        )
        items = []
        for step, node, artifact in selected:
            upstream = [
                upstream_artifact
                for predecessor in predecessors.get(step.node_key, [])
                for upstream_artifact in step_by_node[predecessor].output_artifacts
            ]
            projected = self._artifact_projection(
                organization_id,
                artifact,
                run_id=str(run.run_id),
                manifest_id=str(snapshot.read_reference.manifest_id),
                manifest_version=snapshot.read_reference.manifest_version,
                asset_id=node.asset_id,
                asset_display_name=asset_context[node.asset_id]["display_name"],
                module_owner=node.target_module,
                step_run_id=str(step.step_run_id),
                upstream=upstream,
            )
            items.append(
                {
                    **projected,
                    "is_current_attempt": is_current,
                    "history_status": "CURRENT" if is_current else "HISTORICAL",
                }
            )
        next_offset = offset + len(selected)
        return items, str(next_offset) if next_offset < len(candidates) else None

    def assets(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        with self._read_uow() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                return []
            steps = {
                step.node_key: step for step in uow.store.list_steps(organization_id, run.run_id)
            }
        context = self._asset_context(organization_id, snapshot)
        results: list[dict[str, Any]] = []
        for asset in snapshot.assets:
            nodes = [node for node in snapshot.nodes if node.asset_id == asset.asset_id]
            route = next(node.target_module for node in nodes if node.node_key.endswith(":read"))
            asset_steps = [steps[node.node_key] for node in nodes]
            states = [step.state for step in asset_steps]
            outputs = [
                (node.target_module, artifact)
                for node in nodes
                for artifact in steps[node.node_key].output_artifacts
            ]
            branch_status = self._branch_status(states)
            results.append(
                {
                    "asset_id": asset.asset_id,
                    "display_name": context[asset.asset_id]["display_name"],
                    "provider_asset_id": asset.provider_asset_id,
                    "safe_provider_path": context[asset.asset_id]["safe_provider_path"],
                    "source_display_name": context[asset.asset_id]["source_display_name"],
                    "data_kind": asset.data_kind,
                    "mime_type": asset.mime_type,
                    "provider_version": asset.provider_version,
                    "checksum": asset.checksum,
                    "size": asset.size,
                    "route": route,
                    "route_label": "MongoDB → M02" if route == "L2-M02" else "Tài liệu → M03",
                    "branch_status": branch_status,
                    "current_or_failed_module": next(
                        (
                            node.target_module
                            for node in nodes
                            if steps[node.node_key].state
                            in {
                                "READY",
                                "DISPATCHED",
                                "RUNNING",
                                "RETRY_WAIT",
                                "FAILED",
                                "QUARANTINED",
                            }
                        ),
                        None,
                    ),
                    "step_states": {
                        node.target_module: steps[node.node_key].state for node in nodes
                    },
                    "step_summary": [
                        {
                            "step_run_id": str(steps[node.node_key].step_run_id),
                            "module_owner": node.target_module,
                            "operation": node.operation,
                            "state": steps[node.node_key].state,
                            "output_count": len(steps[node.node_key].output_artifacts),
                        }
                        for node in sorted(
                            nodes, key=lambda item: self._pipeline_order(item.target_module)
                        )
                    ],
                    "output_count": len(outputs),
                    "normalized_output_count": sum(module == "L2-M04" for module, _ in outputs),
                    "entity_output_count": sum(module == "L2-M05" for module, _ in outputs),
                }
            )
        return sorted(results, key=lambda item: str(item["display_name"]).casefold())

    def outputs(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        current = self.run(organization_id, run_id)
        return [
            {
                **output,
                "is_current_attempt": bool(current.get("is_latest_attempt")),
                "history_status": ("CURRENT" if current.get("is_latest_attempt") else "HISTORICAL"),
            }
            for step in self.steps(organization_id, run_id)
            for output in step["outputs"]
        ]

    @_invalidates_run_projection
    def process_manifest(self, organization_id: str, manifest_id: str) -> dict[str, Any]:
        payload = self._layer1.publication_event(manifest_id, organization_id)
        self._celery.send_task(
            CONSUME_MANIFEST_TASK,
            args=[payload.decode("utf-8")],
            queue=M01_QUEUE,
            ignore_result=True,
        )
        return {
            "manifest_id": manifest_id,
            "state": "QUEUED",
            "message": "\u0110\u00e3 x\u1ebfp h\u00e0ng x\u1eed l\u00fd b\u1eb1ng Layer 2 qua M01.",
        }

    @_invalidates_run_projection
    def control(
        self,
        organization_id: str,
        run_id: str,
        action: str,
        actor_id: str,
    ) -> dict[str, Any]:
        with self._workflow.uow_factory() as uow:
            current = uow.store.get_run(organization_id, UUID(run_id))
            lineage = (
                ()
                if current is None
                else uow.store.list_lineage(organization_id, current.root_run_id)
            )
        if current is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
        referenced = {
            item.replay_of_run_id for item in lineage if item.replay_of_run_id is not None
        }
        leaves = [item for item in lineage if item.run_id not in referenced]
        if leaves:
            current = max(leaves, key=lambda item: str(item.run_id))
        command = WorkflowControlCommandV1(
            command_id=uuid4(),
            organization_id=organization_id,
            run_id=current.run_id,
            action="REPLAY" if action in {"retry", "restart"} else "CANCEL",
            expected_revision=current.revision,
            actor_id=actor_id,
            reason_code=(
                "L2-M01-OPERATOR-FRESH-RESTART"
                if action == "restart"
                else "L2-M01-OPERATOR-REQUEST"
            ),
            requested_at=datetime.now(UTC),
            correlation=CorrelationV1(correlation_id=uuid4()),
        )
        outcome = self._workflow.control_run(command)
        if action in {"retry", "restart"} and self._dispatch_run is not None:
            self._dispatch_run(organization_id, outcome.outcome_run_id)
        return {
            "run_id": str(outcome.outcome_run_id),
            "state": "QUEUED" if action in {"retry", "restart"} else "CANCELLED",
            "revision": outcome.resulting_revision,
            "restart_mode": (
                "FROM_SCRATCH"
                if action == "restart"
                else "REUSE_COMMITTED"
                if action == "retry"
                else None
            ),
        }

    @_invalidates_run_projection
    def delete_process(
        self,
        organization_id: str,
        run_id: str,
        actor_id: str,
    ) -> dict[str, Any]:
        try:
            with self._workflow.uow_factory() as uow:
                selected = uow.store.get_run(organization_id, UUID(run_id))
                if selected is None:
                    raise KeyError(run_id)
                lineage_run_ids = tuple(
                    str(item.run_id)
                    for item in uow.store.list_lineage(organization_id, selected.root_run_id)
                )
            root_run_id, deleted_attempts = self._workflow.delete_process(
                organization_id, UUID(run_id)
            )
        except (KeyError, ValueError):
            raise GatewayUnavailable(
                "MANAGEMENT_NOT_FOUND", "Layer 2 process was not found", 404
            ) from None
        deleted_observations = 0
        if self._policy_registry is not None:
            deleted_observations = int(
                self._policy_registry.delete_observations(organization_id, lineage_run_ids)
            )
        return {
            "root_run_id": str(root_run_id),
            "deleted_attempts": deleted_attempts,
            "deleted_normalization_observations": deleted_observations,
            "state": "DELETED",
            "deleted_by": actor_id,
        }

    @staticmethod
    def _branch_status(states: list[str]) -> str:
        for state in ("FAILED", "QUARANTINED", "RUNNING", "DISPATCHED", "RETRY_WAIT", "READY"):
            if state in states:
                return state
        if states and all(state in {"SUCCEEDED", "SKIPPED"} for state in states):
            return "SUCCEEDED"
        if "CANCELLED" in states:
            return "CANCELLED"
        return "PENDING"

    def _artifact_projection(
        self,
        organization_id: str,
        artifact: ImmutableArtifactReferenceV1,
        *,
        run_id: str,
        manifest_id: str,
        manifest_version: int,
        asset_id: str,
        asset_display_name: str,
        module_owner: str,
        step_run_id: str,
        upstream: list[ImmutableArtifactReferenceV1],
    ) -> dict[str, Any]:
        projected: dict[str, Any] = {
            **artifact.model_dump(mode="json"),
            "run_id": run_id,
            "manifest_id": manifest_id,
            "manifest_version": manifest_version,
            "asset_id": asset_id,
            "asset_display_name": asset_display_name,
            "step_run_id": step_run_id,
            "module_owner": module_owner,
            "upstream_artifact_ids": [str(item.artifact_id) for item in upstream],
            "item_count": None,
            "created_at": None,
            "resolution": None,
            "decision_summary": None,
        }
        if artifact.artifact_kind == "NORMALIZATION_BATCH" and self._normalization_resolver:
            with suppress(Exception):
                reference = self._resolve_reference(organization_id, artifact)
                projected["item_count"] = reference.output_count
        if artifact.artifact_kind == "ENTITY_RESOLUTION_BATCH" and self._entity_batch_reader:
            # Sealed batches are immutable: summarize each once.  Steps and
            # outputs are listed every few seconds; re-reading thousands of
            # decisions and snapshots per poll made the run pages slow.
            cached = None
            with suppress(Exception):
                cached = self._m05_batch_summary(organization_id, artifact)
            if cached is not None:
                projected["item_count"] = cached["snapshot_count"]
                projected["decision_summary"] = cached["decision_summary"]
                projected["resolution"] = cached["resolution"]
        return projected
