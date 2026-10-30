"""Layer 5 facade over public M01 contracts and immutable Layer 2 references."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from celery import Celery

from data_platform.layer2.processing_workflow.composition import ProcessingWorkflowComposition
from data_platform.layer2.processing_workflow.public.v1 import (
    CorrelationV1,
    WorkflowControlCommandV1,
)

from .application import GatewayService, GatewayUnavailable

M01_QUEUE = "layer2.processing-workflow.v1"
CONSUME_MANIFEST_TASK = "layer2.m01.consume_manifest"


class Layer2ManagementFacade:
    """Safe management projection; document/record bodies never cross this boundary."""

    def __init__(
        self,
        workflow: ProcessingWorkflowComposition,
        celery: Celery,
        layer1_gateway: GatewayService,
        *,
        runtime_status: dict[str, str] | None = None,
        dispatch_run: Callable[[str, UUID], None] | None = None,
    ) -> None:
        self._workflow = workflow
        self._celery = celery
        self._layer1 = layer1_gateway
        self._runtime_status = runtime_status or {
            "L2-M01": "AVAILABLE",
            "L2-M02": "NOT_REGISTERED",
            "L2-M03": "NOT_REGISTERED",
            "L2-M04": "NOT_REGISTERED",
            "L2-M05": "NOT_REGISTERED",
            "L2-M06": "NOT_IMPLEMENTED",
            "L2-M07": "NOT_IMPLEMENTED",
            "L2-M08": "NOT_IMPLEMENTED",
        }
        self._dispatch_run = dispatch_run

    def overview(self, organization_id: str) -> dict[str, Any]:
        runs, _ = self.runs(organization_id, limit=200)
        states = [str(item["state"]) for item in runs]
        return {
            "total_runs": len(runs),
            "running_runs": sum(state in {"PLANNED", "RUNNING"} for state in states),
            "failed_runs": states.count("FAILED"),
            "completed_m01_m05_runs": states.count("SUCCEEDED"),
            "normalized_outputs": sum(int(item["normalized_outputs"]) for item in runs),
            "entity_outputs": sum(int(item["entity_outputs"]) for item in runs),
            "needs_review": sum(int(item["needs_review"]) for item in runs),
            "runtime": self._runtime_status,
            "completion_label": "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05",
        }

    def runs(
        self, organization_id: str, *, cursor: str | None = None, limit: int = 50
    ) -> tuple[list[dict[str, Any]], str | None]:
        page = self._workflow.read_runs(organization_id, cursor=cursor, limit=limit)
        return [
            self._run_projection(organization_id, item) for item in page.items
        ], page.next_cursor

    def run(self, organization_id: str, run_id: str) -> dict[str, Any]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            return self._run_projection(organization_id, run, uow=uow)

    def steps(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                raise GatewayUnavailable(
                    "MANAGEMENT_DEPENDENCY_FAILED", "workflow snapshot is unavailable", 503
                )
            nodes = {node.node_key: node for node in snapshot.nodes}
            return [
                {
                    "step_run_id": str(step.step_run_id),
                    "node_key": step.node_key,
                    "module_owner": nodes[step.node_key].target_module,
                    "operation": nodes[step.node_key].operation,
                    "state": step.state,
                    "attempt": step.attempt,
                    "fencing_token": step.fencing_token,
                    "checkpoint_reference_id": (
                        str(step.checkpoint_reference_id) if step.checkpoint_reference_id else None
                    ),
                    "effect_receipt_id": step.effect_receipt_id,
                    "output_count": len(step.output_artifacts),
                    "outputs": [
                        artifact.model_dump(mode="json") for artifact in step.output_artifacts
                    ],
                }
                for step in uow.store.list_steps(organization_id, run.run_id)
            ]

    def assets(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        with self._workflow.uow_factory() as uow:
            run = uow.store.get_run(organization_id, UUID(run_id))
            if run is None:
                raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "Layer 2 run was not found", 404)
            snapshot = uow.store.get_snapshot(organization_id, run.snapshot_id)
            if snapshot is None:
                return []
            steps = {
                step.node_key: step for step in uow.store.list_steps(organization_id, run.run_id)
            }
            return [
                {
                    "asset_id": asset.asset_id,
                    "data_kind": asset.data_kind,
                    "mime_type": asset.mime_type,
                    "provider_version": asset.provider_version,
                    "route": next(
                        node.target_module
                        for node in snapshot.nodes
                        if node.asset_id == asset.asset_id and node.node_key.endswith(":read")
                    ),
                    "step_states": {
                        node.target_module: steps[node.node_key].state
                        for node in snapshot.nodes
                        if node.asset_id == asset.asset_id
                    },
                }
                for asset in snapshot.assets
            ]

    def outputs(self, organization_id: str, run_id: str) -> list[dict[str, Any]]:
        return [
            {**output, "step_run_id": step["step_run_id"], "module_owner": step["module_owner"]}
            for step in self.steps(organization_id, run_id)
            for output in step["outputs"]
        ]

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

    def control(
        self,
        organization_id: str,
        run_id: str,
        action: str,
        actor_id: str,
    ) -> dict[str, Any]:
        current = self.run(organization_id, run_id)
        command = WorkflowControlCommandV1(
            command_id=uuid4(),
            organization_id=organization_id,
            run_id=UUID(run_id),
            action="REPLAY" if action == "retry" else "CANCEL",
            expected_revision=int(current["revision"]),
            actor_id=actor_id,
            reason_code="L2-M01-OPERATOR-REQUEST",
            requested_at=datetime.now(UTC),
            correlation=CorrelationV1(correlation_id=uuid4()),
        )
        outcome = self._workflow.control_run(command)
        if action == "retry" and self._dispatch_run is not None:
            self._dispatch_run(organization_id, outcome.outcome_run_id)
        return {
            "run_id": str(outcome.outcome_run_id),
            "state": "QUEUED" if action == "retry" else "CANCEL_REQUESTED",
            "revision": outcome.resulting_revision,
        }

    def entities(self, organization_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        runs, _ = self.runs(organization_id, limit=min(limit, 200))
        results: list[dict[str, Any]] = []
        for run in runs:
            for step in self.steps(organization_id, str(run["run_id"])):
                if step["module_owner"] != "L2-M05":
                    continue
                for output in step["outputs"]:
                    results.append(
                        {
                            "entity_id": output["artifact_id"],
                            "artifact_kind": output["artifact_kind"],
                            "version": output["artifact_version"],
                            "checksum": output["checksum_sha256"],
                            "run_id": run["run_id"],
                            "decision": "UNAVAILABLE",
                            "review_workflow": "M08_NOT_IMPLEMENTED",
                        }
                    )
        return results[:limit]

    def entity(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        for item in self.entities(organization_id, limit=200):
            if item["entity_id"] == entity_id:
                return item
        raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "entity result was not found", 404)

    def _run_projection(
        self, organization_id: str, run: Any, *, uow: Any | None = None
    ) -> dict[str, Any]:
        def project(active_uow: Any) -> dict[str, Any]:
            snapshot = active_uow.store.get_snapshot(organization_id, run.snapshot_id)
            steps = active_uow.store.list_steps(organization_id, run.run_id)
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
                }
            }
            nodes = {} if snapshot is None else {node.node_key: node for node in snapshot.nodes}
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
            reference = None if snapshot is None else snapshot.read_reference
            return {
                "run_id": str(run.run_id),
                "root_run_id": str(run.root_run_id),
                "replay_of_run_id": str(run.replay_of_run_id) if run.replay_of_run_id else None,
                "organization_id": run.organization_id,
                "correlation_id": str(run.correlation_id),
                "state": run.state,
                "completion_label": (
                    "Ho\u00e0n th\u00e0nh ph\u1ea1m vi M01\u2013M05"
                    if run.state == "SUCCEEDED"
                    else None
                ),
                "revision": run.revision,
                "source_id": str(reference.source_id) if reference else None,
                "config_version_id": str(reference.config_version_id) if reference else None,
                "manifest_id": str(reference.manifest_id) if reference else None,
                "manifest_version": reference.manifest_version if reference else None,
                "policy_id": snapshot.policy_id if snapshot else None,
                "policy_version": snapshot.policy_version if snapshot else None,
                "snapshot_checksum": run.snapshot_checksum,
                "deadline_at": run.deadline_at.isoformat(),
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
                "normalized_outputs": normalized,
                "entity_outputs": entities,
                "needs_review": 0,
            }

        if uow is not None:
            return project(uow)
        with self._workflow.uow_factory() as active_uow:
            return project(active_uow)


__all__ = [
    "CONSUME_MANIFEST_TASK",
    "M01_QUEUE",
    "Layer2ManagementFacade",
]
