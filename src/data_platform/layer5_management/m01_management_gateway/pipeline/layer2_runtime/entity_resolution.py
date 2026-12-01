"""L2-M05 policies, progress, explorer and reviews."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterator
from contextlib import suppress
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    DecideEntityReviewRequestV1,
    EntityResolutionBatchReadRequestV1,
    EntityResolutionPolicyV1,
    EntityReviewAction,
    EntitySchemaAssignmentV1,
    GoldFixtureVersionV1,
    ResolutionPolicyRecordV1,
    ResolutionPolicyState,
    SegmentPromotionV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.entity_explorer import (
    EntityExplorer,
    ExplorerAsset,
    ExplorerSources,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_capabilities import (
    REASON_MESSAGES_VI,
)

from .common import _invalidates_run_projection
from .normalization import NormalizationViews


class EntityResolutionViews(NormalizationViews):
    """L2-M05 policies, progress, explorer and reviews."""

    def resolution_policies(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_policies(organization_id)
        )

    def create_resolution_policy(
        self, organization_id: str, payload: dict[str, Any], actor_id: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            policy = EntityResolutionPolicyV1.model_validate(payload.get("policy", {}))
            record_payload = {
                **dict(payload.get("record", {})),
                "policy_id": policy.policy_id,
                "policy_version": policy.policy_version,
                "policy_checksum": policy.policy_checksum,
                "created_by": actor_id,
            }
            record = ResolutionPolicyRecordV1.model_validate(record_payload)
            if record.state != ResolutionPolicyState.DRAFT:
                raise ValueError("new policy versions must begin in DRAFT")
            self._resolution_policy_registry.register_policy(organization_id, record, policy)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_POLICY_INVALID", str(error), 422) from error
        return record.identity

    def resolution_policy_versions(
        self, organization_id: str, policy_id: str
    ) -> list[dict[str, Any]]:
        return [
            item
            for item in self.resolution_policies(organization_id)
            if item.get("policy_id") == policy_id
        ]

    def activate_resolution_policy(
        self, organization_id: str, policy_id: str, policy_version: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            record = self._resolution_policy_registry.activate_policy(
                organization_id, policy_id, policy_version
            )
        except ValueError as error:
            raise GatewayUnavailable(
                "L2_M05_POLICY_ACTIVATION_REJECTED", str(error), 422
            ) from error
        return str(record.identity)

    def resolution_assignments(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_assignments(organization_id)
        )

    def create_resolution_assignment(self, organization_id: str, payload: dict[str, Any]) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            assignment = EntitySchemaAssignmentV1.model_validate(payload)
            self._resolution_policy_registry.register_schema_assignment(organization_id, assignment)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_ASSIGNMENT_INVALID", str(error), 422) from error
        return assignment.assignment_id

    def resolution_promotions(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]], self._resolution_policy_registry.list_promotions(organization_id)
        )

    def resolution_gold_fixtures(self, organization_id: str) -> list[dict[str, Any]]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        return cast(
            list[dict[str, Any]],
            self._resolution_policy_registry.list_gold_fixtures(organization_id),
        )

    def create_resolution_gold_fixture(self, organization_id: str, payload: dict[str, Any]) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            fixture = GoldFixtureVersionV1.model_validate(payload.get("fixture", {}))
            labels = dict(payload.get("labels", {}))
            self._resolution_policy_registry.register_gold_fixture(organization_id, fixture, labels)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_GOLD_FIXTURE_INVALID", str(error), 422) from error
        return fixture.fixture_checksum

    def promote_resolution_segment(
        self, organization_id: str, payload: dict[str, Any], operator_id: str
    ) -> str:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            promotion = SegmentPromotionV1.model_validate({**payload, "operator_id": operator_id})
            self._resolution_policy_registry.promote(organization_id, promotion)
        except ValueError as error:
            raise GatewayUnavailable("L2_M05_PROMOTION_REJECTED", str(error), 422) from error
        return promotion.promotion_id

    def evaluate_resolution_policy(
        self, organization_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        if self._resolution_policy_registry is None:
            raise GatewayUnavailable(
                "L2_M05_POLICY_REGISTRY_UNAVAILABLE", "policy registry unavailable"
            )
        try:
            evaluation = self._resolution_policy_registry.evaluate_policy(organization_id, payload)
        except (KeyError, ValueError) as error:
            raise GatewayUnavailable("L2_M05_EVALUATION_REJECTED", str(error), 422) from error
        return self._safe_projection(evaluation)

    def resolution_collection(
        self, organization_id: str, collection: str, *, limit: int = 200
    ) -> list[dict[str, Any]]:
        allowed = {
            "members",
            "candidates",
            "features",
            "decisions",
            "review_requirements",
            "snapshots",
            "relations",
            "transitions",
            "evaluations",
        }
        if collection not in allowed or self._resolution_runtime is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable"
            )
        with self._resolution_runtime.uow_factory() as uow:
            values = uow.store.list_collection(collection, organization_id, limit=limit)
        return [self._safe_projection(value) for value in values]

    def resolution_candidate(self, organization_id: str, candidate_id: str) -> dict[str, Any]:
        if self._resolution_runtime is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable"
            )
        with self._resolution_runtime.uow_factory() as uow:
            head = uow.store.get("candidate_pair_heads", organization_id, candidate_id)
            candidate = (
                uow.store.get(
                    "candidates",
                    organization_id,
                    f"{candidate_id}:{head['candidate_version']}",
                )
                if isinstance(head, dict)
                else None
            )
            vectors = uow.store.list_collection("features", organization_id, limit=500)
            decisions = uow.store.list_collection("decisions", organization_id, limit=500)
            requirements = uow.store.list_collection(
                "review_requirements", organization_id, limit=500
            )
        if candidate is None:
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "candidate was not found", 404)
        projected = self._safe_projection(candidate)
        version = projected.get("candidate_version")

        def matches(value: Any) -> bool:
            item = self._safe_projection(value)
            return (
                item.get("candidate_id") == candidate_id
                and item.get("candidate_version") == version
            )

        vector = next((self._safe_projection(item) for item in vectors if matches(item)), None)
        decision = next((self._safe_projection(item) for item in decisions if matches(item)), None)
        requirement = next(
            (self._safe_projection(item) for item in requirements if matches(item)), None
        )
        member_ids = [
            projected.get("left_member_version_id"),
            projected.get("right_member_version_id"),
        ]
        with self._resolution_runtime.uow_factory() as uow:
            member_summaries = [
                self._safe_projection(item)
                for member_id in member_ids
                if member_id
                and (item := uow.store.get("member_profiles", organization_id, str(member_id)))
                is not None
            ]
        return {
            **projected,
            "feature_vector": vector,
            "decision": decision,
            "review_requirement": requirement,
            "member_summaries": member_summaries,
        }

    def _prewarm_m05_batches(self, organization_id: str) -> None:
        if self._entity_batch_reader is None:
            return
        projected, _ = self.runs(organization_id, limit=200)
        run_ids = [
            UUID(str(item["run_id"])) for item in projected if item.get("is_latest_attempt", True)
        ]
        for _, _, steps in self._run_states(organization_id, run_ids):
            for step in steps:
                for artifact in step.output_artifacts:
                    if artifact.artifact_kind == "ENTITY_RESOLUTION_BATCH":
                        self._m05_batch_summary(organization_id, artifact)

    def entity_resolution_readiness(self, organization_id: str) -> dict[str, Any]:
        """Project current source runs that may participate in one M05 cohort."""
        projected, _ = self.runs(organization_id, limit=200)
        latest = [item for item in projected if item.get("is_latest_attempt", True)]
        items: list[dict[str, Any]] = []
        by_id = {UUID(str(item["run_id"])): item for item in latest}
        for run, snapshot, run_steps in self._run_states(organization_id, tuple(by_id)):
            run_id, item = run.run_id, by_id[run.run_id]
            nodes = {node.node_key: node for node in snapshot.nodes}
            steps = {step.node_key: step for step in run_steps}
            m04 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M04"]
            m05 = [steps[key] for key, node in nodes.items() if node.target_module == "L2-M05"]
            legacy = bool(m05) and any(
                nodes[step.node_key].activation_mode != "MANUAL" for step in m05
            )
            failed = sum(
                step.state in {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"} for step in m04
            )
            m04_succeeded = sum(step.state == "SUCCEEDED" for step in m04)
            m05_started = sum(step.state != "PENDING" for step in m05)
            m05_pending = sum(step.state == "PENDING" for step in m05)
            m05_succeeded = sum(step.state == "SUCCEEDED" for step in m05)
            # Dispatched but not finished: the gate is open and work is in
            # flight.  A resumed attempt (Tiếp tục) instead carries the
            # reused SUCCEEDED steps plus PENDING ones: it must be opened
            # again, otherwise its remaining M05 work can never start.
            m05_in_flight = (
                m05_started
                - m05_succeeded
                - sum(
                    step.state in {"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED", "SKIPPED"}
                    for step in m05
                )
            )
            ready = (
                bool(m04)
                and bool(m05)
                and not legacy
                and run.state == "RUNNING"
                and m04_succeeded == len(m04)
            )
            if legacy:
                reason = "LEGACY_RUN_RESTART_REQUIRED"
            elif failed:
                reason = "NORMALIZATION_FAILED"
            elif run.state != "RUNNING":
                reason = "RUN_NOT_ACTIVE"
            elif m04_succeeded != len(m04):
                reason = "NORMALIZATION_INCOMPLETE"
            elif m05_in_flight:
                reason = "ENTITY_RESOLUTION_STARTED"
            elif not m05_pending:
                reason = "ENTITY_RESOLUTION_COMPLETED"
            else:
                reason = None
            items.append(
                {
                    "run_id": str(run_id),
                    "source_id": item.get("source_id"),
                    "source_display_name": item.get("source_display_name") or item.get("source_id"),
                    "manifest_id": item.get("manifest_id"),
                    "manifest_version": item.get("manifest_version"),
                    "run_state": run.state,
                    "m04_total": len(m04),
                    "m04_succeeded": m04_succeeded,
                    "m04_failed": failed,
                    "m05_total": len(m05),
                    "m05_started": m05_started,
                    "m05_succeeded": m05_succeeded,
                    "m05_pending": m05_pending,
                    "resumable": bool(m05_succeeded and m05_pending),
                    "ready": ready and reason is None,
                    "blocking_reason": reason,
                }
            )
        return {
            "items": items,
            "minimum_sources": 2,
            "ready_sources": sum(bool(item["ready"]) for item in items),
        }

    def _m05_workload(self, organization_id: str, artifacts: list[Any]) -> int | None:
        """M04 normalized outputs one M05 step consumes (immutable, cached)."""
        total = 0
        for artifact in artifacts:
            key = str(artifact.artifact_id)
            if key not in self._m05_workloads:
                try:
                    self._m05_workloads[key] = self._normalization_reference(
                        organization_id, artifact
                    ).output_count
                except GatewayUnavailable:
                    return None
            total += self._m05_workloads[key]
        return total

    def entity_resolution_progress(self, organization_id: str) -> dict[str, Any]:
        """Live M05 progress of the started cohort: steps, M04 records and results.

        Everything is read from durable state (M01 steps, M05 terminal effects
        and row counts), so the view survives API restarts; only the rate used
        for the time estimate is observed by this process.
        """
        projected, _ = self.runs(organization_id, limit=200)
        latest = [item for item in projected if item.get("is_latest_attempt", True)]
        effect_keys: dict[str, str] = {}
        runs: list[dict[str, Any]] = []
        by_id = {UUID(str(item["run_id"])): item for item in latest}
        states = self._run_states(organization_id, tuple(by_id))
        self._prime_normalization_references(
            organization_id,
            [
                artifact
                for _, _, run_steps in states
                for s in run_steps
                for artifact in s.output_artifacts
            ],
        )
        for run, snapshot, steps in states:
            item = by_id[run.run_id]
            nodes = {node.node_key: node for node in snapshot.nodes}
            step_by_node = {step.node_key: step for step in steps}
            m05 = [step for step in steps if nodes[step.node_key].target_module == "L2-M05"]
            # A run joins the progress view once its M05 gate was opened at
            # least once; its PENDING steps are then work that has not
            # started yet (e.g. a resumed attempt), never "done".
            if not any(step.state != "PENDING" for step in m05):
                continue
            predecessors: dict[str, list[str]] = defaultdict(list)
            for edge in snapshot.edges:
                predecessors[edge.successor].append(edge.predecessor)
            # A workflow snapshot is immutable: resolve its asset names once.
            assets = self._m05_asset_names.get(str(run.snapshot_id))
            if assets is None:
                assets = self._asset_context(organization_id, snapshot)
                self._m05_asset_names[str(run.snapshot_id)] = assets
            step_items: list[dict[str, Any]] = []
            for step in m05:
                node = nodes[step.node_key]
                upstream = [
                    artifact
                    for predecessor in predecessors.get(step.node_key, [])
                    if predecessor in step_by_node
                    for artifact in step_by_node[predecessor].output_artifacts
                    if artifact.artifact_kind == "NORMALIZATION_BATCH"
                ]
                if step.state == "SUCCEEDED" and step.semantic_effect_key:
                    effect_keys[str(step.step_run_id)] = f"{step.semantic_effect_key}:terminal"
                step_items.append(
                    {
                        "step_run_id": str(step.step_run_id),
                        "asset_id": node.asset_id,
                        "asset_display_name": assets.get(node.asset_id, {}).get(
                            "display_name", node.asset_id
                        ),
                        "state": step.state,
                        "attempt": step.attempt,
                        "workload_outputs": self._m05_workload(organization_id, upstream),
                        "error_code": step.terminal_reason_code,
                        "error_message": REASON_MESSAGES_VI.get(
                            str(step.terminal_reason_code or ""), step.terminal_reason_code
                        ),
                    }
                )
            runs.append(
                {
                    "run_id": str(run.run_id),
                    "source_id": item.get("source_id"),
                    "source_display_name": item.get("source_display_name") or item.get("source_id"),
                    "steps": step_items,
                }
            )
        effects: dict[str, Any] = {}
        totals: dict[str, int | None] = {name: None for name, _ in self._M05_TOTALS}
        if self._resolution_runtime is not None:
            with self._resolution_runtime.uow_factory() as uow:
                if effect_keys:
                    effects = uow.store.get_many(
                        "effects", organization_id, tuple(effect_keys.values())
                    )
                counter = getattr(uow.store, "count_collection", None)
                if callable(counter):
                    totals = {
                        name: int(counter(collection, organization_id))
                        for name, collection in self._M05_TOTALS
                    }
        out_of_scope: dict[str, int] = defaultdict(int)
        purged: dict[str, int] = defaultdict(int)
        overall = {
            "steps": 0,
            "succeeded": 0,
            "running": 0,
            "queued": 0,
            "not_started": 0,
            "failed": 0,
        }
        workload_total = workload_done = 0
        for run_item in runs:
            summary = {
                "steps": 0,
                "succeeded": 0,
                "running": 0,
                "queued": 0,
                "not_started": 0,
                "failed": 0,
            }
            run_total = run_done = members = 0
            for step_item in run_item["steps"]:
                effect = effects.get(effect_keys.get(step_item["step_run_id"], ""))
                effect = effect if isinstance(effect, dict) else {}
                step_item["members"] = effect.get("members")
                step_item["out_of_scope"] = effect.get("out_of_scope") or {}
                for reason, count in step_item["out_of_scope"].items():
                    out_of_scope[str(reason)] += int(count)
                for code, count in (effect.get("purged_blocks") or {}).items():
                    purged[str(code)] += int(count)
                members += int(effect.get("members") or 0)
                state = step_item["state"]
                summary["steps"] += 1
                bucket = (
                    "succeeded"
                    if state == "SUCCEEDED"
                    else "running"
                    if state in self._M05_ACTIVE_STATES
                    else "failed"
                    if state in self._M05_FAILED_STATES
                    else "not_started"
                    if state == "PENDING"
                    else "queued"
                )
                summary[bucket] += 1
                workload = step_item["workload_outputs"]
                if workload is None:
                    continue
                run_total += workload
                if state == "SUCCEEDED":
                    run_done += workload
            run_item["summary"] = summary
            run_item["workload_total"] = run_total
            run_item["workload_done"] = run_done
            run_item["members"] = members
            run_item["percent"] = (
                round(run_done * 100 / run_total, 1)
                if run_total
                else round(summary["succeeded"] * 100 / summary["steps"], 1)
            )
            run_item["running_steps"] = [
                item for item in run_item["steps"] if item["state"] in self._M05_ACTIVE_STATES
            ]
            run_item["failed_steps"] = [
                item for item in run_item["steps"] if item["state"] in self._M05_FAILED_STATES
            ]
            run_item["steps"].sort(
                key=lambda item: (
                    {"RUNNING": 0, "FAILED": 1, "QUARANTINED": 1}.get(item["state"], 2),
                    str(item["asset_display_name"]).casefold(),
                )
            )
            for key in overall:
                overall[key] += summary[key]
            workload_total += run_total
            workload_done += run_done
        if not runs:
            state = "NOT_STARTED"
        elif overall["failed"]:
            pending = overall["running"] + overall["queued"]
            state = "RUNNING_WITH_FAILURES" if pending else "FAILED"
        elif overall["succeeded"] == overall["steps"]:
            state = "SUCCEEDED"
        elif not overall["running"] and not overall["queued"]:
            # Remaining steps exist but nothing is dispatched: the M05 gate
            # has to be opened (again) for them.
            state = "WAITING_FOR_START"
        else:
            state = "RUNNING"
        # Every source of the cohort must finish; one source's record volume
        # (60k Mongo records vs 120 documents) must not hide the other's.
        percent = (
            round(sum(float(item["percent"]) for item in runs) / len(runs), 1) if runs else 0.0
        )
        # One solo M05 worker serves every source in dispatch order, so each
        # source is estimated from its own observed rate and the cohort total
        # is their sum.  A source that has not progressed yet (still queued
        # behind another) has no rate: it is reported, never extrapolated
        # from another source's very different records-per-step.
        remaining_total = 0
        unknown_sources: list[str] = []
        for run_item in runs:
            summary = run_item["summary"]
            active = bool(summary["running"] or summary["queued"])
            run_estimate = self._m05_estimate(
                str(run_item["run_id"]),
                int(run_item["workload_done"]),
                int(run_item["workload_total"]),
                int(summary["succeeded"]),
                int(summary["steps"]),
                "RUNNING" if active else "IDLE",
            )
            run_estimate["queued_behind_other_sources"] = bool(
                active and not summary["running"] and run_estimate["remaining_seconds"] is None
            )
            run_item["estimate"] = run_estimate
            if not active:
                continue
            if run_estimate["remaining_seconds"] is None:
                unknown_sources.append(str(run_item["source_display_name"] or run_item["run_id"]))
            else:
                remaining_total += int(run_estimate["remaining_seconds"])
        estimate = {
            "remaining_seconds": remaining_total if remaining_total else None,
            "partial": bool(unknown_sources),
            "unknown_sources": unknown_sources,
        }
        return {
            "state": state,
            "percent": percent,
            "steps": overall,
            "workload_total": workload_total,
            "workload_done": workload_done,
            "totals": totals,
            "out_of_scope": dict(out_of_scope),
            "purged_blocks": dict(purged),
            "estimate": estimate,
            "runs": runs,
        }

    def _m05_estimate(
        self,
        cohort: str,
        done: int,
        total: int,
        steps_done: int,
        steps_total: int,
        state: str,
    ) -> dict[str, Any]:
        """Remaining-time estimate from the rate this process has observed."""
        now = datetime.now(UTC)
        if state not in {"RUNNING", "RUNNING_WITH_FAILURES"}:
            # Measure the rate only while work flows; a wait before (re)opening
            # the gate must not dilute it.
            self._m05_observations.pop(cohort, None)
            return {"observed_seconds": 0, "remaining_seconds": None}
        first = self._m05_observations.setdefault(cohort, (now, done, steps_done))
        started, done_at_first, steps_at_first = first
        elapsed = (now - started).total_seconds()
        if elapsed < 30:
            return {"observed_seconds": round(elapsed), "remaining_seconds": None}
        rate = (done - done_at_first) / elapsed
        step_rate = (steps_done - steps_at_first) / elapsed
        remaining: float | None = None
        if rate > 0 and total:
            remaining = (total - done) / rate
        elif step_rate > 0 and not total:
            remaining = (steps_total - steps_done) / step_rate
        return {
            "observed_seconds": round(elapsed),
            "remaining_seconds": None if remaining is None else round(remaining),
            "records_per_minute": round(rate * 60, 1),
            "steps_per_minute": round(step_rate * 60, 2),
        }

    def _explorer_sources(self, organization_id: str) -> ExplorerSources:
        """Assets, M04 batches and scope decisions of the cohort M05 consumed."""
        assets: dict[str, ExplorerAsset] = {}
        projected, _ = self.runs(organization_id, limit=200)
        by_id = {
            UUID(str(item["run_id"])): item
            for item in projected
            if item.get("is_latest_attempt", True)
        }
        states = self._run_states(organization_id, tuple(by_id))
        self._prime_normalization_references(
            organization_id,
            [
                artifact
                for _, _, run_steps in states
                for s in run_steps
                for artifact in s.output_artifacts
            ],
        )
        for run, snapshot, run_steps in states:
            item = by_id[run.run_id]
            nodes = {node.node_key: node for node in snapshot.nodes}
            kinds = {asset.asset_id: asset.data_kind for asset in snapshot.assets}
            context = self._m05_asset_names.get(str(run.snapshot_id))
            if context is None:
                context = self._asset_context(organization_id, snapshot)
                self._m05_asset_names[str(run.snapshot_id)] = context
            for step in run_steps:
                node = nodes.get(step.node_key)
                if node is None or node.target_module != "L2-M04" or node.asset_id in assets:
                    continue
                artifact = next(
                    (
                        output
                        for output in step.output_artifacts
                        if output.artifact_kind == "NORMALIZATION_BATCH"
                    ),
                    None,
                )
                names = context.get(node.asset_id, {})
                assets[node.asset_id] = ExplorerAsset(
                    asset_id=node.asset_id,
                    display_name=names.get("display_name", node.asset_id),
                    source_display_name=str(
                        item.get("source_display_name")
                        or names.get("source_display_name")
                        or item.get("source_id")
                    ),
                    data_kind=kinds.get(node.asset_id),
                    records=(
                        None
                        if artifact is None
                        else self._m05_workload(organization_id, [artifact])
                    ),
                    artifact=artifact,
                )
        out_of_scope: dict[str, int] = {}
        by_asset: dict[str, dict[str, int]] = {}
        with suppress(Exception):
            progress = self.entity_resolution_progress(organization_id)
            out_of_scope = dict(progress.get("out_of_scope", {}))
            for run_item in progress.get("runs", []):
                for step in run_item.get("steps", []):
                    if step.get("out_of_scope"):
                        by_asset[str(step["asset_id"])] = dict(step["out_of_scope"])

        def read_outputs(artifact: ImmutableArtifactReferenceV1) -> Iterator[Any]:
            reference = self._normalization_reference(organization_id, artifact)
            cursor: str | None = None
            while True:
                page = self._read_normalized_page(organization_id, reference, cursor)
                yield from page.outputs
                cursor = page.next_cursor
                if cursor is None:
                    return

        return ExplorerSources(
            assets=assets,
            read_outputs=read_outputs,
            out_of_scope=out_of_scope,
            out_of_scope_by_asset=by_asset,
        )

    def _require_explorer(self) -> EntityExplorer:
        if self._explorer is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable", 503
            )
        return self._explorer

    def entity_explorer_summary(self, organization_id: str) -> dict[str, Any]:
        return self._require_explorer().summary(organization_id)

    def review_decision_events(self, organization_id: str) -> dict[str, Any]:
        """Recorded human review decisions (M05 pairs, M08 semantic results) for the audit view.

        M05 decisions come from the explorer index only when it is already loaded; the audit
        view never triggers an explorer build.
        """
        m05 = None if self._explorer is None else self._explorer.decided_reviews(organization_id)
        m08: list[dict[str, Any]] | None = None
        if self._quality is not None:
            m08 = [
                {
                    key: item.get(key)
                    for key in (
                        "requirement_id",
                        "decision_id",
                        "artifact_id",
                        "asset_id",
                        "semantic_key",
                        "action",
                        "reason",
                        "actor_id",
                        "decided_at",
                        "effect_state",
                        "receipt_state",
                    )
                }
                for item in self._quality.queries.requirements(organization_id)
                if item.get("decided_at")
            ]
        return {"m05": m05, "m08": m08}

    def entity_explorer_entities(
        self,
        organization_id: str,
        *,
        entity_type: str | None,
        query: str | None,
        facet: str | None,
        offset: int,
        limit: int,
    ) -> dict[str, Any]:
        return self._require_explorer().entities(
            organization_id,
            entity_type=entity_type,
            query=query,
            facet=facet,
            offset=offset,
            limit=limit,
        )

    def entity_explorer_entity(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        explorer = self._require_explorer()
        found = explorer.entity(organization_id, entity_id)
        if found is None:
            status = explorer.status(organization_id)
            if status["state"] != "READY":
                raise GatewayUnavailable(
                    "L2_M05_EXPLORER_BUILDING", "entity explorer is still loading", 503
                )
            raise GatewayUnavailable("MANAGEMENT_NOT_FOUND", "entity was not found", 404)
        return found

    def entity_explorer_reviews(
        self,
        organization_id: str,
        *,
        offset: int,
        limit: int,
        review_status: str | None = None,
    ) -> dict[str, Any]:
        return self._require_explorer().reviews(
            organization_id, offset=offset, limit=limit, review_status=review_status
        )

    def decide_entity_review(
        self,
        organization_id: str,
        review_requirement_id: str,
        *,
        action: str,
        actor_id: str,
        note: str | None = None,
    ) -> dict[str, Any]:
        """Approve or reject one review group (every requirement of the entity pair)."""
        runtime = self._resolution_runtime
        decide = getattr(runtime, "decide_review", None)
        if runtime is None or decide is None:
            raise GatewayUnavailable(
                "L2_M05_RUNTIME_UNAVAILABLE", "entity-resolution runtime unavailable", 503
            )
        try:
            selected = EntityReviewAction(action)
        except ValueError as exc:
            raise GatewayUnavailable(
                "L2-M05-REVIEW-ACTION-INVALID", "action must be APPROVE or REJECT", 422
            ) from exc
        explorer = self._explorer
        group = (
            None
            if explorer is None
            else explorer.review_group(organization_id, review_requirement_id)
        )
        requirement_ids = (
            list(group.get("requirement_ids") or [review_requirement_id])
            if group is not None
            else [review_requirement_id]
        )
        if review_requirement_id not in requirement_ids:
            requirement_ids.insert(0, review_requirement_id)
        decisions: list[dict[str, Any]] = []
        created = 0
        for requirement_id in requirement_ids:
            try:
                outcome = decide(
                    DecideEntityReviewRequestV1(
                        organization_id=organization_id,
                        review_requirement_id=requirement_id,
                        action=selected,
                        actor_id=actor_id[:128],
                        note=(note or None) if note is None else note.strip()[:500] or None,
                    )
                )
            except ValueError as exc:
                code = str(getattr(exc, "code", "") or "L2-M05-REVIEW-INVALID")
                status = (
                    404
                    if code == "L2-M05-REVIEW-NOT-FOUND"
                    else 409
                    if code
                    in {
                        "L2-M05-REVIEW-ALREADY-DECIDED",
                        "L2-M05-REVIEW-STALE",
                        "L2-M05-REVIEW-MERGE-NOT-SUPPORTED",
                    }
                    else 422
                )
                raise GatewayUnavailable(code, REASON_MESSAGES_VI.get(code, code), status) from exc
            created += int(outcome.created)
            decisions.append(outcome.decision.model_dump(mode="json"))
        relation_ids = tuple(item["relation_id"] for item in decisions if item.get("relation_id"))
        relations: list[dict[str, Any]] = []
        if relation_ids:
            with runtime.uow_factory() as uow:
                found = uow.store.get_many("relations", organization_id, relation_ids)
            relations = [
                value.model_dump(mode="json") if hasattr(value, "model_dump") else dict(value)
                for value in found.values()
            ]
        review = (
            None
            if explorer is None
            else explorer.apply_review_decisions(organization_id, decisions, relations)
        )
        return {
            "action": selected.value,
            "requirements": len(decisions),
            "created": created,
            "relations_created": len(relations),
            "decisions": decisions,
            "review": review,
        }

    @_invalidates_run_projection
    def start_entity_resolution(
        self,
        organization_id: str,
        run_ids: tuple[str, ...],
    ) -> dict[str, Any]:
        try:
            outcome = self._workflow.start_entity_resolution(
                organization_id, tuple(UUID(item) for item in run_ids)
            )
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M05-INVALID-RUN-ID"
            raise GatewayUnavailable(code, str(code), 422) from exc
        if self._dispatch_run is not None:
            # The application use case has already created M05 intents.  This callback
            # flushes the durable outbox; its ordinary dispatch pass cannot reopen the gate.
            for run_id in outcome.run_ids:
                self._dispatch_run(organization_id, run_id)
        return {
            "cohort_id": outcome.cohort_id,
            "run_ids": [str(item) for item in outcome.run_ids],
            "dispatched_steps": outcome.dispatched_steps,
            "outcome": outcome.outcome,
        }

    def entities(
        self, organization_id: str, *, limit: int = 100, include_history: bool = False
    ) -> list[dict[str, Any]]:
        """Current canonical entities (read model over every M05 output)."""
        del include_history  # snapshots are superseded in place; heads are current
        page = self._require_explorer().entities(
            organization_id, entity_type=None, query=None, facet=None, offset=0, limit=limit
        )
        return [
            {
                "projection_kind": "CANONICAL_ENTITY",
                "entity_version": item["version"],
                "linked_record_count": item["member_count"],
                "history_status": "CURRENT",
                **item,
            }
            for item in page["items"]
        ]

    def entity(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        return {
            "projection_kind": "CANONICAL_ENTITY",
            **self.entity_explorer_entity(organization_id, entity_id),
        }

    def entity_versions(self, organization_id: str, entity_id: str) -> list[dict[str, Any]]:
        return [self.entity(organization_id, entity_id)]

    def _m05_batch_summary(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> dict[str, Any]:
        """Summary of a sealed (immutable) M05 batch, computed once and kept on disk."""
        key = f"{artifact.artifact_id}:{artifact.checksum_sha256}"
        cached = self._derived.get("m05-batch-summary", organization_id, key)
        if isinstance(cached, dict):
            return cached
        summary = self._summarize_m05_batch(organization_id, artifact)
        self._derived.put_many("m05-batch-summary", organization_id, {key: summary})
        return summary

    def _summarize_m05_batch(
        self, organization_id: str, artifact: ImmutableArtifactReferenceV1
    ) -> dict[str, Any]:
        reader = cast(
            Callable[[EntityResolutionBatchReadRequestV1], Any], self._entity_batch_reader
        )
        cursor: str | None = None
        zones: defaultdict[str, int] = defaultdict(int)
        reasons: defaultdict[str, int] = defaultdict(int)
        hard_conflicts = decisions = snapshots = relations = 0
        while True:
            page = reader(
                EntityResolutionBatchReadRequestV1(
                    organization_id=organization_id,
                    consumer_module="L5-MANAGEMENT",
                    batch_id=artifact.artifact_id,
                    root_checksum=artifact.checksum_sha256,
                    cursor=cursor,
                    page_size=500,
                )
            )
            snapshots += len(page.snapshots)
            relations += len(page.relations)
            for decision in page.decisions:
                decisions += 1
                zones[str(decision.decision_zone)] += 1
                for code in decision.reason_codes:
                    reasons[str(code)] += 1
                hard_conflicts += sum(str(item.severity) == "FATAL" for item in decision.conflicts)
            cursor = getattr(page, "next_cursor", None)
            if cursor is None:
                break
        deterministic = sum(
            count for code, count in reasons.items() if code.startswith("DETERMINISTIC_")
        )
        return {
            "snapshot_count": snapshots,
            "decision_summary": {
                "AUTO_LINK": zones["AUTO_LINK"],
                "NEEDS_REVIEW": zones["NEEDS_REVIEW"],
                "NO_LINK": zones["NO_LINK"],
                "hard_conflicts": hard_conflicts,
                "decision_count": decisions,
                "deterministic_links": deterministic,
                "relation_count": relations,
            },
            "resolution": {
                # Deterministic links on trusted identifiers / exact typed
                # references; everything ambiguous goes to human review.
                "mode": "DETERMINISTIC_THEN_REVIEW",
                "auto_link_enabled": deterministic > 0,
                "snapshot_count": snapshots,
                "relation_count": relations,
            },
        }
