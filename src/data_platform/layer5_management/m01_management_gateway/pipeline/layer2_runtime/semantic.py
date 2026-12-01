"""L2-M06 progress, artifacts and profiles."""

from __future__ import annotations

from collections import Counter
from contextlib import suppress
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline import semantic_profiles
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_capabilities import (
    REASON_MESSAGES_VI,
)

from .common import _invalidates_run_projection
from .entity_resolution import EntityResolutionViews


class SemanticViews(EntityResolutionViews):
    """L2-M06 progress, artifacts and profiles."""

    def semantic_artifacts(self, organization_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return the safe M06 collection projection.

        The production profile does not enable M06 until its owner runtime is
        configured.  An unavailable optional stage therefore has no
        authoritative artifacts; it is an empty collection, not a failed
        management request.
        """
        del organization_id, limit
        return []

    def chunk_artifacts(self, organization_id: str, *, limit: int = 100) -> list[dict[str, Any]]:
        """Return the safe M07 collection projection without raw vectors."""
        del organization_id, limit
        return []

    # -- L2-M06 semantic enrichment ------------------------------------------
    def _require_semantic(self) -> Any:
        if self._semantic_runtime is None:
            raise GatewayUnavailable(
                "L2-M06-NOT-CONFIGURED", "semantic enrichment runtime is not configured", 503
            )
        return self._semantic_runtime

    def _m06_runs(self, organization_id: str) -> list[dict[str, Any]]:
        """Latest attempts with their M05/M06 step states (shared by M06 views)."""
        return self._m06_cache.get_or_compute(
            organization_id, lambda: self._m06_runs_uncached(organization_id)
        )

    def _m06_runs_uncached(self, organization_id: str) -> list[dict[str, Any]]:
        projected, _ = self.runs(organization_id, limit=200)
        by_id = {
            UUID(str(item["run_id"])): item
            for item in projected
            if item.get("is_latest_attempt", True)
        }
        result: list[dict[str, Any]] = []
        for run, snapshot, steps in self._run_states(organization_id, tuple(by_id)):
            nodes = {node.node_key: node for node in snapshot.nodes}
            assets = self._m05_asset_names.get(str(run.snapshot_id))
            if assets is None:
                assets = self._asset_context(organization_id, snapshot)
                self._m05_asset_names[str(run.snapshot_id)] = assets
            result.append(
                {
                    "run": run,
                    "item": by_id[run.run_id],
                    "policy_id": snapshot.policy_id,
                    "nodes": nodes,
                    "m05": [s for s in steps if nodes[s.node_key].target_module == "L2-M05"],
                    "m06": [s for s in steps if nodes[s.node_key].target_module == "L2-M06"],
                    "m07": [s for s in steps if nodes[s.node_key].target_module == "L2-M07"],
                    "m08": [s for s in steps if nodes[s.node_key].target_module == "L2-M08"],
                    "assets": assets,
                }
            )
        return result

    def semantic_enrichment_readiness(self, organization_id: str) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for entry in self._m06_runs(organization_id):
            run, nodes, m05, m06 = entry["run"], entry["nodes"], entry["m05"], entry["m06"]
            activation = {nodes[step.node_key].activation_mode for step in m06}
            m05_succeeded = sum(step.state == "SUCCEEDED" for step in m05)
            m06_pending = sum(step.state == "PENDING" for step in m06)
            m06_succeeded = sum(step.state == "SUCCEEDED" for step in m06)
            m06_active = sum(
                step.state in {"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"} for step in m06
            )
            mode = (
                "OPEN_GATE"
                if activation == {"MANUAL"} and run.state == "RUNNING"
                else "EXTEND_RUN"
                if "DISABLED" in activation
                and run.state in {"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"}
                else "RERUN_M06"
                if activation == {"MANUAL"}
                and run.state in {"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"}
                else None
            )
            if not m05:
                reason = "ENTITY_RESOLUTION_NOT_CONFIGURED"
            elif m05_succeeded != len(m05):
                reason = "ENTITY_RESOLUTION_INCOMPLETE"
            elif m06_active:
                reason = "SEMANTIC_ENRICHMENT_STARTED"
            elif m06 and m06_succeeded == len(m06) and mode != "RERUN_M06":
                reason = "SEMANTIC_ENRICHMENT_COMPLETED"
            elif mode is None:
                reason = "RUN_NOT_ELIGIBLE"
            else:
                reason = None
            items.append(
                {
                    "run_id": str(run.run_id),
                    "source_id": entry["item"].get("source_id"),
                    "source_display_name": entry["item"].get("source_display_name")
                    or entry["item"].get("source_id"),
                    "run_state": run.state,
                    "policy_id": entry["policy_id"],
                    "m05_total": len(m05),
                    "m05_succeeded": m05_succeeded,
                    "m06_total": len(m06),
                    "m06_pending": m06_pending,
                    "m06_succeeded": m06_succeeded,
                    "start_mode": mode,
                    "ready": reason is None,
                    "blocking_reason": reason,
                    # Re-run M05 (+ M06 afterwards) on a finished run, e.g. after
                    # an M05 policy change such as identifier aliases.
                    "can_refresh_m05": bool(m05)
                    and bool(m06)
                    and m05_succeeded == len(m05)
                    and not m06_active
                    and run.state in {"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"},
                }
            )
        registry = self._semantic_registry
        bindings: list[dict[str, Any]] = []
        if registry is not None:
            with suppress(Exception):
                bindings = registry.list_bindings(organization_id)
        return {
            "available": self._semantic_runtime is not None
            and getattr(self._workflow, "start_semantic_enrichment", None) is not None,
            "mode": self._semantic_model.get("mode", "RULE_ONLY"),
            "model": self._semantic_model,
            "items": items,
            "ready_sources": sum(bool(item["ready"]) for item in items),
            "bindings": bindings,
        }

    @_invalidates_run_projection
    def start_semantic_enrichment(
        self,
        organization_id: str,
        run_ids: tuple[str, ...],
        *,
        refresh_entity_resolution: bool = False,
    ) -> dict[str, Any]:
        self._require_semantic()
        start = getattr(self._workflow, "start_semantic_enrichment", None)
        if start is None:
            raise GatewayUnavailable(
                "L2-M06-NOT-CONFIGURED", "semantic enrichment gate is not composed", 503
            )
        try:
            identifiers = tuple(UUID(item) for item in run_ids)
            outcome = (
                start(organization_id, identifiers, refresh_entity_resolution=True)
                if refresh_entity_resolution
                else start(organization_id, identifiers)
            )
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M06-INVALID-RUN-ID"
            raise GatewayUnavailable(code, REASON_MESSAGES_VI.get(code, code), 422) from exc
        if self._dispatch_run is not None:
            for run_id in outcome.run_ids:
                self._dispatch_run(organization_id, run_id)
        return {
            "cohort_id": outcome.cohort_id,
            "run_ids": [str(item) for item in outcome.run_ids],
            "extended": [
                {"from_run_id": str(old), "run_id": str(new)} for old, new in outcome.extended
            ],
            "dispatched_steps": outcome.dispatched_steps,
            "outcome": outcome.outcome,
        }

    def semantic_enrichment_progress(self, organization_id: str) -> dict[str, Any]:
        runtime = self._require_semantic()
        runs: list[dict[str, Any]] = []
        effect_keys: dict[str, str] = {}
        for entry in self._m06_runs(organization_id):
            m06, nodes = entry["m06"], entry["nodes"]
            if not m06 or all(nodes[step.node_key].activation_mode == "DISABLED" for step in m06):
                continue
            if all(step.state == "PENDING" for step in m06):
                continue
            step_items = []
            for step in m06:
                node = nodes[step.node_key]
                if step.state == "SUCCEEDED" and step.semantic_effect_key:
                    effect_keys[str(step.step_run_id)] = step.semantic_effect_key
                step_items.append(
                    {
                        "step_run_id": str(step.step_run_id),
                        "asset_id": node.asset_id,
                        "asset_display_name": entry["assets"]
                        .get(node.asset_id, {})
                        .get("display_name", node.asset_id),
                        "state": step.state,
                        "attempt": step.attempt,
                        "error_code": step.terminal_reason_code,
                        "error_message": REASON_MESSAGES_VI.get(
                            str(step.terminal_reason_code or ""), step.terminal_reason_code
                        ),
                    }
                )
            runs.append(
                {
                    "run_id": str(entry["run"].run_id),
                    "source_display_name": entry["item"].get("source_display_name")
                    or entry["item"].get("source_id"),
                    "steps": step_items,
                }
            )
        effects: dict[str, Any] = {}
        if effect_keys:
            with runtime.uow_factory() as uow:
                effects = uow.store.get_many(
                    "effects", organization_id, tuple(effect_keys.values())
                )
        overall: Counter[str] = Counter()
        artifacts: Counter[str] = Counter()
        dispositions: Counter[str] = Counter()
        tiers: Counter[str] = Counter()
        model_usage: Counter[str] = Counter()
        for run_item in runs:
            summary: Counter[str] = Counter()
            for step_item in run_item["steps"]:
                effect = effects.get(effect_keys.get(step_item["step_run_id"], ""))
                result = (effect or {}).get("summary", {}) if isinstance(effect, dict) else {}
                step_item["artifacts"] = result.get("artifacts")
                step_item["by_kind"] = result.get("by_kind", {})
                step_item["by_disposition"] = result.get("by_disposition", {})
                for key, value in (result.get("by_kind") or {}).items():
                    artifacts[str(key)] += int(value)
                for key, value in (result.get("by_disposition") or {}).items():
                    dispositions[str(key)] += int(value)
                for key, value in (result.get("by_tier") or {}).items():
                    tiers[str(key)] += int(value)
                model = result.get("model") or {}
                step_item["model"] = model or None
                for key in (
                    "asked",
                    "calls",
                    "cache_hits",
                    "skipped_budget",
                    "skipped_circuit",
                    "failures",
                    "rejected_items",
                    "input_tokens",
                    "output_tokens",
                ):
                    model_usage[key] += int(model.get(key, 0) or 0)
                state = step_item["state"]
                bucket = (
                    "succeeded"
                    if state == "SUCCEEDED"
                    else "running"
                    if state == "RUNNING"
                    else "failed"
                    if state in self._M05_FAILED_STATES
                    else "not_started"
                    if state == "PENDING"
                    else "queued"
                )
                summary[bucket] += 1
                summary["steps"] += 1
            run_item["summary"] = dict(summary)
            run_item["percent"] = (
                round(summary["succeeded"] * 100 / summary["steps"], 1) if summary["steps"] else 0.0
            )
            run_item["steps"].sort(
                key=lambda item: (
                    {"RUNNING": 0, "FAILED": 1}.get(item["state"], 2),
                    str(item["asset_display_name"]).casefold(),
                )
            )
            overall.update(summary)
        if not runs:
            state = "NOT_STARTED"
        elif overall["failed"]:
            state = "RUNNING_WITH_FAILURES" if overall["running"] + overall["queued"] else "FAILED"
        elif overall["succeeded"] == overall["steps"]:
            state = "SUCCEEDED"
        elif not overall["running"] and not overall["queued"]:
            state = "WAITING_FOR_START"
        else:
            state = "RUNNING"
        return {
            "state": state,
            "percent": round(overall["succeeded"] * 100 / overall["steps"], 1)
            if overall["steps"]
            else 0.0,
            "steps": {
                key: int(overall[key])
                for key in ("steps", "succeeded", "running", "queued", "not_started", "failed")
            },
            "artifacts_by_kind": dict(artifacts),
            "artifacts_by_disposition": dict(dispositions),
            "artifacts_by_tier": dict(tiers),
            "model": {**self._semantic_model, "usage": dict(model_usage)},
            "runs": runs,
        }

    def _semantic_head_rows(self, organization_id: str) -> list[dict[str, Any]]:
        runtime = self._require_semantic()
        # Tens of thousands of head rows: concurrent cold requests wait for one load.
        with self._semantic_heads_lock, runtime.uow_factory() as uow:
            count = int(uow.store.count_collection("artifact_heads", organization_id))
            cached = self._semantic_heads.get(organization_id)
            if cached is not None and cached[0] == count:
                return cached[1]
            rows = [
                dict(item)
                for item in uow.store.list_raw_collection("artifact_heads", organization_id)
                if isinstance(item, dict)
            ]
            rows.sort(key=lambda item: (str(item.get("kind")), str(item.get("semantic_key"))))
            self._semantic_heads[organization_id] = (count, rows)
        return rows

    def semantic_enrichment_summary(self, organization_id: str) -> dict[str, Any]:
        rows = self._semantic_head_rows(organization_id)
        by_key: Counter[str] = Counter()
        for row in rows:
            key = str(row.get("semantic_key") or "")
            parts = key.split(".")
            family = ".".join(parts[:2]) if key.startswith(("document.", "relation.")) else key
            by_key[family] += 1
        policy: dict[str, Any] | None = None
        registry = self._semantic_registry
        if registry is not None:
            with suppress(Exception):
                binding = registry.current("policy", organization_id)
                if binding is not None:
                    document = registry.document("policy", organization_id, binding.checksum)
                    policy = {
                        "object_id": binding.object_id,
                        "version": binding.version,
                        "checksum": binding.checksum,
                        "rule_pack": document.get("rule_pack"),
                        "topics": [item["code"] for item in document.get("topics", ())],
                        "claims": [item["predicate"] for item in document.get("claims", ())],
                        "document_types": [
                            item["code"] for item in document.get("document_types", ())
                        ],
                        "first_response_sla": document.get("first_response_sla", {}).get(
                            "threshold_minutes"
                        ),
                    }
        return {
            "artifacts": len(rows),
            "by_kind": dict(Counter(str(row.get("kind")) for row in rows)),
            "by_disposition": dict(Counter(str(row.get("disposition")) for row in rows)),
            "by_kind_disposition": dict(
                Counter(f"{row.get('kind')}:{row.get('disposition')}" for row in rows)
            ),
            "by_semantic_key": dict(by_key.most_common()),
            "by_tier": dict(Counter(str(row.get("tier") or "UNKNOWN") for row in rows)),
            "model": self._semantic_model,
            "policy": policy,
        }

    def semantic_enrichment_artifacts(
        self,
        organization_id: str,
        *,
        kind: str | None = None,
        disposition: str | None = None,
        key_prefix: str | None = None,
        subject_id: str | None = None,
        offset: int = 0,
        limit: int = 25,
    ) -> dict[str, Any]:
        runtime = self._require_semantic()
        rows = self._semantic_head_rows(organization_id)
        selected = [
            row
            for row in rows
            if (kind is None or row.get("kind") == kind)
            and (disposition is None or row.get("disposition") == disposition)
            and (key_prefix is None or str(row.get("semantic_key", "")).startswith(key_prefix))
        ]
        if subject_id is not None:
            # Subject filtering needs the artifact body; bounded by the filtered set.
            with runtime.uow_factory() as uow:
                bodies = uow.store.get_many(
                    "artifacts", organization_id, tuple(str(row["artifact_id"]) for row in selected)
                )
            selected = [
                row
                for row in selected
                if self._semantic_subject_id(bodies.get(str(row["artifact_id"]))) == subject_id
                or self._semantic_object_id(bodies.get(str(row["artifact_id"]))) == subject_id
            ]
        window = selected[offset : offset + limit]
        items = self._semantic_load(organization_id, [str(row["artifact_id"]) for row in window])
        return {
            "items": items,
            "total": len(selected),
            "next_offset": offset + limit if offset + limit < len(selected) else None,
        }

    def _semantic_load(self, organization_id: str, artifact_ids: list[str]) -> list[dict[str, Any]]:
        """Artifact projections (body + payload) in the order asked, one round trip each."""
        unique = list(dict.fromkeys(artifact_ids))
        if not unique:
            return []
        runtime = self._require_semantic()
        with runtime.uow_factory() as uow:
            bodies = uow.store.get_many("artifacts", organization_id, tuple(unique))
            payload_ids: list[str] = []
            for value in bodies.values():
                artifact = self._semantic_body(value).get("artifact", {})
                payload = artifact.get("payload") or {}
                if payload.get("payload_checksum"):
                    payload_ids.append(str(payload["payload_checksum"]))
            payloads = (
                uow.store.get_many("payloads", organization_id, tuple(payload_ids))
                if payload_ids
                else {}
            )
        return [
            self._semantic_projection(organization_id, self._semantic_body(bodies[item]), payloads)
            for item in unique
            if bodies.get(item) is not None
        ]

    # -- enriched profiles -------------------------------------------------
    def _semantic_file_map(self, organization_id: str) -> tuple[dict[str, str], dict[str, str]]:
        """(M04 batch id -> asset id, asset id -> file name) over the latest runs."""
        entries = self._m06_runs(organization_id)
        key = tuple(sorted(str(entry["run"].run_id) for entry in entries))
        cached = self._semantic_files.get(organization_id)
        if cached is not None and cached[0] == key:
            return cached[1], cached[2]
        batches: dict[str, str] = {}
        names: dict[str, str] = {}
        run_ids = tuple(entry["run"].run_id for entry in entries)
        with self._read_uow() as uow:
            steps_by_run = uow.store.list_steps_for_runs(organization_id, run_ids)
        for entry in entries:
            nodes = entry["nodes"]
            for step in steps_by_run.get(entry["run"].run_id, ()):
                node = nodes.get(step.node_key)
                if node is None or node.target_module != "L2-M04":
                    continue
                for artifact in step.output_artifacts:
                    batches[str(artifact.artifact_id)] = str(node.asset_id)
            for asset_id, asset in entry["assets"].items():
                name = str(asset.get("display_name") or asset_id)
                if name.lower().endswith(".pdf"):
                    names[str(asset_id)] = name
        self._semantic_files[organization_id] = (key, batches, names)
        return batches, names

    def _semantic_head_index(self, organization_id: str) -> semantic_profiles.HeadIndex:
        rows = self._semantic_head_rows(organization_id)
        batches, _ = self._semantic_file_map(organization_id)
        # One builder at a time: concurrent cold requests must not each download the bodies.
        with self._semantic_index_lock:
            cached = self._semantic_index.get(organization_id)
            if cached is not None and cached.count == len(rows):
                return cached
            missing = [row for row in rows if "subject_id" not in row]
            if missing:
                batches = dict(batches)
                self._fill_semantic_head_columns(organization_id, missing, batches)
            built = semantic_profiles.build_head_index(rows, batches, len(rows))
            self._semantic_index[organization_id] = built
        return built

    def _fill_semantic_head_columns(
        self, organization_id: str, rows: list[dict[str, Any]], batches: dict[str, str]
    ) -> None:
        """Heads written before the index columns existed: derive them from the bodies.

        Artifact bodies are immutable, so each one is read once per process even when new
        heads make the head list reload.
        """
        index = self._explorer_index(organization_id)
        assets_by_checksum = (
            {}
            if index is None
            else {
                member.output_checksum: str(member.asset_id)
                for member in index.members.values()
                if member.asset_id is not None
            }
        )
        runtime = self._require_semantic()
        for row in rows:
            artifact_id = str(row["artifact_id"])
            if artifact_id not in self._semantic_head_columns:
                stored = self._derived.get("m06-head-columns", organization_id, artifact_id)
                if isinstance(stored, list) and len(stored) == 3:
                    self._semantic_head_columns[artifact_id] = (stored[0], stored[1], stored[2])
        pending = [
            str(row["artifact_id"])
            for row in rows
            if str(row["artifact_id"]) not in self._semantic_head_columns
        ]
        derived: dict[str, Any] = {}
        for start in range(0, len(pending), 2_000):
            chunk = pending[start : start + 2_000]
            with runtime.uow_factory() as uow:
                bodies = uow.store.get_many("artifacts", organization_id, tuple(chunk))
            for artifact_id in chunk:
                body = bodies.get(artifact_id)
                if body is None:
                    continue
                artifact = self._semantic_body(body).get("artifact", {})
                subject = (artifact.get("subject") or {}).get("reference", {})
                self._semantic_head_columns[artifact_id] = (
                    subject.get("object_id"),
                    self._semantic_object_id(body)
                    or (artifact.get("linked_entity") or {}).get("object_id"),
                    str(subject.get("checksum")),
                )
                derived[artifact_id] = list(self._semantic_head_columns[artifact_id])
        self._derived.put_many("m06-head-columns", organization_id, derived)
        for row in rows:
            subject_id, object_id, checksum = self._semantic_head_columns.get(
                str(row["artifact_id"]), (None, None, "")
            )
            row["subject_id"] = subject_id
            row["object_id"] = object_id
            asset = assets_by_checksum.get(checksum)
            if asset is not None and "source_batch_id" not in row:
                row["source_batch_id"] = f"asset:{asset}"
                batches[f"asset:{asset}"] = asset

    def _explorer_index(self, organization_id: str) -> Any:
        explorer = self._explorer
        if explorer is None:
            return None
        return explorer._index(organization_id)

    def semantic_profile_search(self, organization_id: str, query: str) -> dict[str, Any]:
        self._require_semantic()
        _, names = self._semantic_file_map(organization_id)
        index = self._explorer_index(organization_id)
        return {
            "items": semantic_profiles.search(index, names, query),
            "explorer_ready": index is not None,
        }

    def semantic_entity_profile(self, organization_id: str, entity_id: str) -> dict[str, Any]:
        self._require_semantic()
        index = self._explorer_index(organization_id)
        if index is None:
            raise GatewayUnavailable(
                "L2-M05-EXPLORER-NOT-READY",
                "Chỉ mục thực thể M05 đang được dựng, hãy thử lại sau ít phút.",
                409,
            )
        heads = self._semantic_head_index(organization_id)
        _, names = self._semantic_file_map(organization_id)
        profile = semantic_profiles.entity_profile(
            index,
            entity_id,
            heads,
            lambda ids: self._semantic_load(organization_id, ids),
            names,
        )
        if profile is None:
            raise GatewayUnavailable("L2-M06-PROFILE-NOT-FOUND", "Không tìm thấy thực thể.", 404)
        return profile

    def semantic_document_profile(self, organization_id: str, asset_id: str) -> dict[str, Any]:
        self._require_semantic()
        heads = self._semantic_head_index(organization_id)
        _, names = self._semantic_file_map(organization_id)
        profile = semantic_profiles.document_profile(
            self._explorer_index(organization_id),
            asset_id,
            heads,
            lambda ids: self._semantic_load(organization_id, ids),
            names,
        )
        if profile is None:
            raise GatewayUnavailable("L2-M06-PROFILE-NOT-FOUND", "Không tìm thấy tài liệu.", 404)
        return profile

    @staticmethod
    def _semantic_body(value: Any) -> dict[str, Any]:
        if value is None:
            return {}
        if hasattr(value, "model_dump"):
            return dict(value.model_dump(mode="json"))
        return dict(value)

    def _semantic_subject_id(self, value: Any) -> str | None:
        artifact = self._semantic_body(value).get("artifact", {})
        found = (artifact.get("subject") or {}).get("reference", {}).get("object_id")
        return None if found is None else str(found)

    def _semantic_object_id(self, value: Any) -> str | None:
        artifact = self._semantic_body(value).get("artifact", {})
        found = ((artifact.get("object_subject") or {}).get("reference") or {}).get("object_id")
        return None if found is None else str(found)

    def _semantic_label(self, organization_id: str, reference: dict[str, Any]) -> str | None:
        explorer = self._explorer
        if explorer is None or not reference:
            return None
        index = explorer._indexes.get(organization_id)
        if index is None:
            return None
        object_id = str(reference.get("object_id"))
        if reference.get("owner") == "L2-M05" and reference.get("kind") == "ENTITY_SNAPSHOT":
            entity = index.entities.get(object_id)
            return None if entity is None else entity.title
        if reference.get("owner") == "L2-M05" and reference.get("kind") == "ENTITY_MEMBER":
            member = index.members.get(object_id)
            if member is None:
                return None
            return next(iter(member.values.values()), None)
        if reference.get("owner") == "L2-M04":
            checksum = reference.get("checksum")
            for member in index.members.values():
                if member.output_checksum == checksum and member.asset_id in index.assets:
                    return index.assets[str(member.asset_id)].display_name
        if reference.get("kind") == "POLICY_REFERENCE":
            return object_id
        return None

    def _semantic_projection(
        self, organization_id: str, body: dict[str, Any], payloads: dict[str, Any]
    ) -> dict[str, Any]:
        artifact = body.get("artifact", {})
        reference = body.get("reference", {})
        payload = artifact.get("payload") or {}
        stored = payloads.get(str(payload.get("payload_checksum") or ""))
        subject = (artifact.get("subject") or {}).get("reference", {})
        object_subject = (artifact.get("object_subject") or {}).get("reference") or {}
        linked = artifact.get("linked_entity") or {}
        confidence = artifact.get("confidence") or {}
        disposition = artifact.get("disposition") or {}
        return {
            "artifact_id": artifact.get("artifact_id"),
            "logical_id": artifact.get("logical_id"),
            "version": artifact.get("version"),
            "kind": artifact.get("artifact_kind"),
            "semantic_key": artifact.get("semantic_key"),
            "disposition": reference.get("disposition") or disposition.get("state"),
            "reason_codes": disposition.get("reason_codes", []),
            "score_bp": confidence.get("decision_score_bp"),
            "calibration_state": confidence.get("calibration_state"),
            "subject": {
                "kind": (artifact.get("subject") or {}).get("kind"),
                "owner": subject.get("owner"),
                "object_kind": subject.get("kind"),
                "object_id": subject.get("object_id"),
                "label": self._semantic_label(organization_id, subject),
            },
            "object": (
                {
                    "owner": object_subject.get("owner"),
                    "object_kind": object_subject.get("kind"),
                    "object_id": object_subject.get("object_id"),
                    "label": self._semantic_label(organization_id, object_subject),
                }
                if object_subject
                else None
            ),
            "linked_entity": (
                {
                    "object_id": linked.get("object_id"),
                    "label": self._semantic_label(organization_id, linked),
                }
                if linked
                else None
            ),
            "value": (stored or {}).get("value") if isinstance(stored, dict) else None,
            "processors": (
                ((stored or {}).get("value") or {}).get("processors")
                if isinstance(stored, dict) and isinstance(stored.get("value"), dict)
                else None
            ),
            "details": {
                key: artifact.get(key)
                for key in (
                    "metadata_type",
                    "value_state",
                    "datatype",
                    "derivation_formula",
                    "mention_type",
                    "link_state",
                    "predicate",
                    "polarity",
                    "modality",
                    "relation_type",
                    "conclusion_code",
                )
                if artifact.get(key) is not None
            },
            "evidence": [
                {
                    "owner": (item.get("evidence") or {}).get("owner"),
                    "kind": (item.get("evidence") or {}).get("kind"),
                    "object_id": (item.get("evidence") or {}).get("object_id"),
                    "support_role": item.get("support_role"),
                }
                for item in artifact.get("evidence", [])[:8]
            ],
            "evidence_count": len(artifact.get("evidence", [])),
            "created_at": artifact.get("created_at"),
        }
