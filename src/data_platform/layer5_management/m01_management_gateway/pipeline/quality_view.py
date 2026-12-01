"""Layer 5 projection of the thesis L2-M08 quality workflow.

Readiness/start of the manual run-level gate, quality reports (run, document,
rule), the published accepted-view manifest and the M06 review queue with
APPROVE / REJECT decisions.  Mixed into :class:`Layer2ManagementFacade`.
"""

from __future__ import annotations

from collections import Counter
from contextlib import suppress
from datetime import datetime
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
    NormalizedArtifactV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.normalized_output_preview import (
    _element_text,
)

_TERMINAL = frozenset({"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"})
_ACTIVE = frozenset({"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"})
_QUALITY_NODE = "run:quality"
_MESSAGES = {
    "L2-M08-NOT-CONFIGURED": "M08 chưa được cấu hình trong runtime hiện tại",
    "L2-M08-RUNS-REQUIRED": "Chưa chọn run",
    "L2-M08-RUN-NOT-FOUND": "Không tìm thấy run",
    "L2-M08-WORK-NOT-CONFIGURED": "Run không có bước M05-M07",
    "L2-M08-UPSTREAM-INCOMPLETE": "Còn bước M05-M07 chưa hoàn tất",
    "L2-M08-RUN-NOT-ELIGIBLE": "Run đang chạy, chưa thể mở M08",
    "L2-M08-INVALID-RUN-ID": "Mã run không hợp lệ",
    "L2-M08-ACTION-NOT-SUPPORTED": "Chỉ hỗ trợ APPROVE hoặc REJECT",
    "L2-M08-REASON-REQUIRED": "Cần nhập lý do (3-500 ký tự)",
    "L2-M08-REVIEW-ALREADY-DECIDED": "Mục này đã được quyết định khác",
    "L2-M08-REVIEW-TASK-NOT-OPEN": "Task đang được người khác giữ",
    "L2-M08-REQUIREMENT-NOT-FOUND": "Không tìm thấy mục cần duyệt",
    "L2-M08-REPORT-NOT-FOUND": "Không tìm thấy báo cáo",
    "L2-M08-MANIFEST-NOT-FOUND": "Không tìm thấy manifest",
}


def _display_value(value: Any) -> Any:
    """M06 document payloads are dicts (``value``, ``processors``, model quote, rule
    hits): return the plain value; a claim has none (the claim *is* its key)."""
    if isinstance(value, dict):
        return value.get("value")
    return value


def _value_extras(value: Any) -> dict[str, Any]:
    """What a document payload says besides its value (e.g. the model's quote)."""
    if not isinstance(value, dict):
        return {}
    return {key: item for key, item in value.items() if key not in {"value", "processors"}}


def _unpublished_decisions(
    queries: Any, organization_id: str, rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Review decisions no M08 evaluation of their lineage has read yet.

    A decision is published only by an M08 run that *started* after it (the run
    reads review results early and stamps ``evaluated_at`` at the end).
    """
    decided = [row for row in rows if row.get("action") and row.get("decided_at")]
    if not decided:
        return []
    latest: dict[str, dict[str, Any]] = {}
    for report in queries.reports(organization_id):  # newest first
        latest.setdefault(str(report.get("root_run_id")), report)
    read_progress = getattr(queries, "progress", None)
    result: list[dict[str, Any]] = []
    for root in sorted({str(row.get("root_run_id")) for row in decided}):
        report = latest.get(root)
        cutoff = None
        if report is not None:
            cutoff = datetime.fromisoformat(str(report["evaluated_at"]))
            progress = (
                None
                if read_progress is None
                else read_progress(organization_id, str(report.get("run_id")))
            )
            if progress and progress.get("state") == "SUCCEEDED" and progress.get("started_at"):
                cutoff = min(cutoff, datetime.fromisoformat(str(progress["started_at"])))
        fresh = [
            row
            for row in decided
            if str(row.get("root_run_id")) == root
            and (cutoff is None or datetime.fromisoformat(str(row["decided_at"])) >= cutoff)
        ]
        if not fresh:
            continue
        applied = [row for row in fresh if row.get("effect_state") == "APPLIED"]
        failed = sum(row.get("effect_state") == "FAILED" for row in fresh)
        result.append(
            {
                "root_run_id": root,
                "approved": sum(row.get("action") == "APPROVE" for row in applied),
                "rejected": sum(row.get("action") == "REJECT" for row in applied),
                "applying": len(fresh) - len(applied) - failed,
                "failed": failed,
            }
        )
    return result


class QualityReviewViews:
    _quality: Any
    _workflow: Any
    _dispatch_run: Any

    def _m06_runs(self, organization_id: str) -> list[dict[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    def _m07_asset_names(self, organization_id: str) -> dict[str, str]:  # pragma: no cover
        raise NotImplementedError

    def _require_quality(self) -> Any:
        if self._quality is None:
            raise GatewayUnavailable(
                "L2-M08-NOT-CONFIGURED", _MESSAGES["L2-M08-NOT-CONFIGURED"], 503
            )
        return self._quality

    @staticmethod
    def _fail(code: str, status: int = 422) -> GatewayUnavailable:
        return GatewayUnavailable(code, _MESSAGES.get(code, code), status)

    # -- readiness / start ----------------------------------------------------------
    def quality_review_readiness(self, organization_id: str) -> dict[str, Any]:
        runtime = self._quality
        items: list[dict[str, Any]] = []
        for entry in self._m06_runs(organization_id):
            run, nodes = entry["run"], entry["nodes"]
            readers = {
                node.asset_id: node.target_module
                for key, node in nodes.items()
                if key.endswith(":read")
            }
            documents = {asset for asset, module in readers.items() if module == "L2-M03"}
            collections = {asset for asset, module in readers.items() if module == "L2-M02"}
            active = {
                module: [
                    step
                    for step in entry.get(module, [])
                    if nodes[step.node_key].activation_mode != "DISABLED"
                ]
                for module in ("m05", "m06", "m07")
            }
            m07 = active["m07"]
            upstream = [step for steps in active.values() for step in steps]
            m08 = entry.get("m08") or []
            quality = nodes.get(_QUALITY_NODE)
            m07_succeeded = sum(step.state == "SUCCEEDED" for step in m07)
            terminal = run.state in _TERMINAL
            m08_state = m08[0].state if m08 else None
            if quality is None:
                mode = "EXTEND_RUN" if terminal else None
            elif quality.activation_mode == "MANUAL" and run.state == "RUNNING":
                mode = "OPEN_GATE"
            elif terminal:
                mode = "RERUN_M08"
            else:
                mode = None
            if not upstream:
                reason = "WORK_NOT_CONFIGURED"
            elif any(step.state != "SUCCEEDED" for step in upstream):
                reason = "UPSTREAM_INCOMPLETE"
            elif m08_state in _ACTIVE:
                reason = "QUALITY_STARTED"
            elif mode is None:
                reason = "RUN_NOT_ELIGIBLE"
            else:
                reason = None
            evaluation = None
            progress = None
            if runtime is not None and m08:
                found = runtime.queries.evaluations_for_run(organization_id, str(run.run_id))
                evaluation = found[-1] if found else None
                read_progress = getattr(runtime.queries, "progress", None)
                if read_progress is not None:
                    progress = read_progress(organization_id, str(run.run_id))
            items.append(
                {
                    "run_id": str(run.run_id),
                    "root_run_id": str(run.root_run_id),
                    "source_display_name": entry["item"].get("source_display_name")
                    or entry["item"].get("source_id"),
                    "run_state": run.state,
                    "policy_id": entry["policy_id"],
                    "unit_kind": "DOCUMENTS"
                    if documents and not collections
                    else "RECORDS"
                    if collections and not documents
                    else "MIXED"
                    if documents
                    else None,
                    "documents": len(documents),
                    "record_collections": len(collections),
                    "inputs": {
                        module.upper(): {
                            "total": len(steps),
                            "succeeded": sum(step.state == "SUCCEEDED" for step in steps),
                        }
                        for module, steps in active.items()
                        if steps
                    },
                    "m07_total": len(m07),
                    "m07_succeeded": m07_succeeded,
                    "m08_state": m08_state,
                    "m08_reason": m08[0].terminal_reason_code if m08 else None,
                    "start_mode": mode,
                    "ready": reason is None,
                    "blocking_reason": reason,
                    "evaluation": evaluation,
                    "progress": progress,
                }
            )
        return {
            "available": runtime is not None
            and getattr(self._workflow, "start_quality_review", None) is not None,
            "bundle": None
            if runtime is None
            else {
                "bundle_id": runtime.bundle_id,
                "checksum": runtime.bundle_checksum,
                "rules": list(runtime.rules),
                "thresholds": {"fail_below_bp": 8000, "pass_from_bp": 9500},
            },
            "items": items,
            "ready_runs": sum(bool(item["ready"]) for item in items),
        }

    def start_quality_review(
        self, organization_id: str, run_ids: tuple[str, ...]
    ) -> dict[str, Any]:
        self._require_quality()
        start = getattr(self._workflow, "start_quality_review", None)
        if start is None:
            raise self._fail("L2-M08-NOT-CONFIGURED", 503)
        try:
            outcome = start(organization_id, tuple(UUID(item) for item in run_ids))
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M08-INVALID-RUN-ID"
            raise self._fail(code) from exc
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

    # -- reports ----------------------------------------------------------------
    def quality_reports(self, organization_id: str) -> dict[str, Any]:
        runtime = self._require_quality()
        return {"items": runtime.queries.reports(organization_id)}

    def quality_report(self, organization_id: str, report_id: str) -> dict[str, Any]:
        runtime = self._require_quality()
        report = runtime.queries.report(organization_id, report_id)
        if report is None:
            raise self._fail("L2-M08-REPORT-NOT-FOUND", 404)
        names = self._asset_names(organization_id, [str(report.get("root_run_id") or "")])
        documents = [
            {**item, "display_name": names.get(item["asset_id"], item.get("display_name"))}
            for item in report.get("documents", [])
        ]
        return {**report, "documents": documents}

    def quality_document_results(
        self, organization_id: str, report_id: str, asset_id: str
    ) -> dict[str, Any]:
        runtime = self._require_quality()
        found = runtime.queries.document_results(organization_id, report_id, asset_id)
        if found is None:
            raise self._fail("L2-M08-REPORT-NOT-FOUND", 404)
        report = runtime.queries.report(organization_id, report_id) or {}
        names = self._asset_names(organization_id, [str(report.get("root_run_id") or "")])
        return {**found, "display_name": names.get(asset_id, asset_id)}

    # -- manifest -----------------------------------------------------------------
    def quality_manifest(
        self, organization_id: str, manifest_id: str, *, entries_per_group: int = 50
    ) -> dict[str, Any]:
        runtime = self._require_quality()
        manifest = runtime.queries.manifest(organization_id, manifest_id)
        if manifest is None:
            raise self._fail("L2-M08-MANIFEST-NOT-FOUND", 404)
        head = runtime.queries.head(organization_id, manifest.scope_key)
        names = self._asset_names(organization_id, [str(manifest.root_run_id)])
        omission_reasons = Counter(
            f"{item.group_kind}:{item.reason_code}" for item in manifest.omissions
        )
        return {
            "manifest_id": manifest.manifest_id,
            "logical_id": manifest.logical_id,
            "version": manifest.version,
            "lifecycle": manifest.lifecycle.value,
            "completeness": manifest.completeness,
            "checksum": manifest.content_checksum,
            "scope_key": manifest.scope_key,
            "root_run_id": manifest.root_run_id,
            "workflow_snapshot_id": manifest.workflow_snapshot_id,
            "input_root": manifest.input_root,
            "policy_root": manifest.policy_root,
            "lineage_root": manifest.lineage_root,
            "quality_report_id": manifest.quality_report_id,
            "head": None
            if head is None
            else {
                "manifest_id": head.manifest_id,
                "revision": head.revision,
                "is_current": head.manifest_id == manifest.manifest_id,
            },
            "groups": [
                {
                    "kind": group.kind,
                    "count": len(group.entries),
                    "entries": [
                        {
                            "logical_id": entry.logical_id,
                            "artifact_id": entry.artifact_id,
                            "version": entry.version,
                            "checksum": entry.checksum,
                            "producer_module": entry.producer_module,
                            "size": entry.size_bytes,
                            "source": [
                                {"asset_id": source, "display_name": names.get(source, source)}
                                for source in entry.source_reference_ids
                            ],
                        }
                        for entry in group.entries[:entries_per_group]
                    ],
                }
                for group in manifest.groups
            ],
            "omissions": {
                "count": len(manifest.omissions),
                "by_reason": dict(omission_reasons),
                "items": [
                    {
                        "group_kind": item.group_kind,
                        "target_id": item.target_id,
                        "reason_code": item.reason_code,
                    }
                    for item in manifest.omissions[:100]
                ],
            },
        }

    # -- catalog (published manifests by scope) ------------------------------------
    def quality_catalog(self, organization_id: str) -> dict[str, Any]:
        """Every M08 manifest version grouped by scope, from reports + lifecycle columns.

        Built from the quality reports (manifest id/version, completeness, stats) and the
        manifest lifecycle columns; manifest payloads are never decrypted here, so the
        per-group entry breakdown stays on the manifest detail route.
        """
        runtime = self._require_quality()
        reports = [
            item for item in runtime.queries.reports(organization_id) if item.get("manifest_id")
        ]
        read_states = getattr(runtime.queries, "manifest_states", None)
        states: dict[str, tuple[int, str]] = (
            read_states(organization_id, tuple(str(item["manifest_id"]) for item in reports))
            if callable(read_states)
            else {}
        )
        scopes: dict[str, dict[str, Any]] = {}
        for item in reports:
            root = str(item.get("root_run_id") or "")
            scope_key = f"run-lineage:{root}"
            manifest_id = str(item["manifest_id"])
            stats = dict(item.get("manifest_stats") or {})
            scope = scopes.setdefault(
                scope_key,
                {
                    "scope_key": scope_key,
                    "root_run_id": root or None,
                    **self._lineage_source(organization_id, root),
                    "versions": [],
                },
            )
            versions: list[dict[str, Any]] = scope["versions"]
            if any(version["manifest_id"] == manifest_id for version in versions):
                continue  # a re-evaluation that reused the same manifest
            versions.append(
                {
                    "manifest_id": manifest_id,
                    "version": item.get("manifest_version"),
                    "lifecycle": states.get(manifest_id, (None, None))[1],
                    "completeness": item.get("completeness"),
                    "report_id": item.get("report_id"),
                    "run_id": item.get("run_id"),
                    "gate": item.get("gate"),
                    "content_score_bp": item.get("content_score_bp"),
                    "evaluated_at": item.get("evaluated_at"),
                    "entries": stats.get("entries"),
                    "omissions": stats.get("omissions"),
                    "manifest_stats": stats,
                }
            )
        items: list[dict[str, Any]] = []
        for scope_key, scope in scopes.items():
            head = runtime.queries.head(organization_id, scope_key)
            versions = sorted(
                scope["versions"], key=lambda value: int(value.get("version") or 0), reverse=True
            )
            head_id = None if head is None else head.manifest_id
            current = next(
                (value for value in versions if value["manifest_id"] == head_id),
                None,
            )
            items.append(
                {
                    **scope,
                    "versions": versions,
                    "head": None
                    if head is None
                    else {"manifest_id": head.manifest_id, "revision": head.revision},
                    "current": current,
                }
            )
        items.sort(key=lambda value: str(value.get("source_display_name") or value["scope_key"]))
        current_versions = [item["current"] for item in items if item["current"] is not None]
        return {
            "items": items,
            "totals": {
                "scopes": len(items),
                "current_manifests": len(current_versions),
                "manifest_versions": sum(len(item["versions"]) for item in items),
                "entries": sum(int(value.get("entries") or 0) for value in current_versions),
                "omissions": sum(int(value.get("omissions") or 0) for value in current_versions),
            },
        }

    def _lineage_source(self, organization_id: str, root_run_id: str) -> dict[str, Any]:
        """``source_id`` / ``source_display_name`` of a run lineage (cached, one run read)."""
        cache: dict[tuple[str, str], dict[str, Any]] = self.__dict__.setdefault(
            "_quality_lineage_sources", {}
        )
        key = (organization_id, root_run_id)
        if key not in cache:
            found: dict[str, Any] = {"source_id": None, "source_display_name": None}
            source_projection = getattr(self, "_source_projection", None)
            with suppress(Exception):
                with self._workflow.uow_factory() as uow:
                    run = uow.store.get_run(organization_id, UUID(root_run_id))
                    snapshot = (
                        None
                        if run is None
                        else uow.store.get_snapshot(organization_id, run.snapshot_id)
                    )
                if snapshot is not None:
                    source_id = str(snapshot.read_reference.source_id)
                    source = (
                        source_projection(organization_id, source_id)
                        if callable(source_projection)
                        else {}
                    )
                    found = {
                        "source_id": source_id,
                        "source_display_name": source.get("display_name"),
                    }
            cache[key] = found
        return dict(cache[key])

    # -- review queue ---------------------------------------------------------------
    def quality_review_requirements(
        self,
        organization_id: str,
        *,
        state: str | None = None,
        asset_id: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> dict[str, Any]:
        runtime = self._require_quality()
        rows = runtime.queries.requirements(organization_id)
        names = self._asset_names(
            organization_id, sorted({str(item.get("root_run_id") or "") for item in rows})
        )
        counts = Counter(str(item.get("state")) for item in rows)
        effects = Counter(str(item.get("effect_state")) for item in rows if item.get("action"))
        selected = [
            item
            for item in rows
            if (state is None or item.get("state") == state)
            and (asset_id is None or item.get("asset_id") == asset_id)
        ]
        selected.sort(key=lambda item: (str(item.get("display_name")), str(item["artifact_id"])))
        page = selected[offset : offset + max(1, min(limit, 200))]
        live = self._semantic_projections(
            organization_id, [str(item["artifact_id"]) for item in page]
        )
        return {
            "total": len(selected),
            "counts": dict(counts),
            "effects": dict(effects),
            "unpublished": _unpublished_decisions(runtime.queries, organization_id, rows),
            "items": [
                {
                    key: item.get(key)
                    for key in (
                        "requirement_id",
                        "artifact_id",
                        "artifact_kind",
                        "semantic_key",
                        "decision_score_bp",
                        "support_coverage_bp",
                        "reason_codes",
                        "evidence",
                        "processors",
                        "unit_kind",
                        "asset_id",
                        "state",
                        "action",
                        "reason",
                        "actor_id",
                        "decided_at",
                        "effect_state",
                        "receipt_state",
                        "result_artifact_id",
                        "version",
                    )
                }
                | {
                    "display_name": names.get(str(item.get("asset_id")), item.get("display_name")),
                    "value": _display_value(live.get(str(item["artifact_id"]), {}).get("value")),
                    "value_details": _value_extras(
                        live.get(str(item["artifact_id"]), {}).get("value")
                    ),
                    "processors": item.get("processors")
                    or live.get(str(item["artifact_id"]), {}).get("processors"),
                }
                for item in page
            ],
        }

    def _semantic_projections(
        self, organization_id: str, artifact_ids: list[str]
    ) -> dict[str, dict[str, Any]]:
        """Value, provenance and evidence roles of the reviewed M06 versions.

        One bulk read of artifact bodies and payloads from the M06 runtime; no
        entity labels are resolved (that index walk made the queue slow).
        """
        runtime = getattr(self, "_semantic_runtime", None)
        if runtime is None or not artifact_ids:
            return {}
        try:
            with runtime.uow_factory() as uow:
                bodies = uow.store.get_many("artifacts", organization_id, tuple(artifact_ids))
                artifacts = {
                    key: (
                        value.model_dump(mode="json")
                        if hasattr(value, "model_dump")
                        else dict(value)
                    ).get("artifact", {})
                    for key, value in bodies.items()
                }
                checksums = tuple(
                    str((artifact.get("payload") or {}).get("payload_checksum"))
                    for artifact in artifacts.values()
                    if (artifact.get("payload") or {}).get("payload_checksum")
                )
                payloads = (
                    uow.store.get_many("payloads", organization_id, checksums) if checksums else {}
                )
        except Exception:  # the queue stays usable when M06 is not composed
            return {}
        found: dict[str, dict[str, Any]] = {}
        for key, artifact in artifacts.items():
            stored = payloads.get(str((artifact.get("payload") or {}).get("payload_checksum")))
            raw = stored.get("value") if isinstance(stored, dict) else None
            found[str(key)] = {
                "value": raw,
                "processors": raw.get("processors") if isinstance(raw, dict) else None,
                "details": {
                    name: artifact.get(name)
                    for name in (
                        "metadata_type",
                        "predicate",
                        "polarity",
                        "modality",
                        "relation_type",
                        "mention_type",
                        "conclusion_code",
                    )
                    if artifact.get(name) is not None
                },
                "evidence": [
                    {
                        "object_id": (item.get("evidence") or {}).get("object_id"),
                        "support_role": item.get("support_role"),
                    }
                    for item in artifact.get("evidence") or []
                ],
            }
        return found

    def _asset_names(self, organization_id: str, root_run_ids: list[str]) -> dict[str, str]:
        """asset id -> display name for the given run lineages (cached per lineage).

        Reads one run + snapshot per lineage instead of projecting every run
        (``_m06_runs`` takes about a minute against the remote database).
        """
        context = getattr(self, "_asset_context", None)
        if context is None:
            return self._m07_asset_names(organization_id)
        cache: dict[tuple[str, str], dict[str, str]] = self.__dict__.setdefault(
            "_quality_asset_names", {}
        )
        names: dict[str, str] = {}
        for root in sorted({item for item in root_run_ids if item}):
            key = (organization_id, root)
            if key not in cache:
                try:
                    with self._workflow.uow_factory() as uow:
                        run = uow.store.get_run(organization_id, UUID(root))
                        snapshot = (
                            None
                            if run is None
                            else uow.store.get_snapshot(organization_id, run.snapshot_id)
                        )
                    assets = {} if snapshot is None else context(organization_id, snapshot)
                    cache[key] = {
                        str(asset): str(value.get("display_name") or asset)
                        for asset, value in assets.items()
                        if asset
                    }
                except Exception:
                    cache[key] = {}
            names.update(cache[key])
        return names

    def _document_elements(
        self, organization_id: str, asset_id: str, run_id: str
    ) -> dict[str, dict[str, Any]]:
        """element id -> {text, reading_order} of the M04 batch the run used (one read)."""
        reader = getattr(self, "_normalized_page_reader", None)
        if reader is None:
            return {}
        with self._workflow.uow_factory() as uow:
            steps = uow.store.list_steps(organization_id, UUID(run_id))
        normalize = next((item for item in steps if item.node_key == f"{asset_id}:normalize"), None)
        if normalize is None or not normalize.output_artifacts:
            return {}
        reference = normalize.output_artifacts[0]
        elements: dict[str, dict[str, Any]] = {}
        cursor: str | None = None
        while True:
            page = reader(
                NormalizationBatchReadRequestV1(
                    organization_id=organization_id,
                    consumer_module="L5-MANAGEMENT",
                    batch_id=reference.artifact_id,
                    root_checksum=reference.checksum_sha256,
                    cursor=cursor,
                    page_size=500,
                )
            )
            for output in page.outputs:
                if not isinstance(output, NormalizedArtifactV1):
                    continue
                for element in output.elements:
                    elements[str(element.document_element_id)] = {
                        "text": _element_text(element.fields),
                        "reading_order": element.reading_order,
                        "output_id": output.output_id,
                    }
            cursor = page.next_cursor
            if cursor is None:
                return elements

    def quality_review_detail(self, organization_id: str, requirement_id: str) -> dict[str, Any]:
        """One review item with what a reviewer needs: value, provenance, evidence text."""
        runtime = self._require_quality()
        requirement = runtime.queries.requirement(organization_id, requirement_id)
        if requirement is None:
            raise self._fail("L2-M08-REQUIREMENT-NOT-FOUND", 404)
        artifact_id = str(requirement["artifact_id"])
        live = self._semantic_projections(organization_id, [artifact_id]).get(artifact_id, {})
        asset_id = str(requirement.get("asset_id") or "")
        try:
            run_id = str(requirement.get("batch_run_id") or requirement.get("root_run_id") or "")
            elements = (
                self._document_elements(organization_id, asset_id, run_id)
                if asset_id and run_id
                else {}
            )
        except Exception:
            elements = {}
        evidence: list[dict[str, Any]] = []
        for item in requirement.get("evidence") or []:
            element = elements.get(str(item.get("object_id")))
            kind = str(item.get("kind"))
            if kind == "NORMALIZED_OUTPUT":
                text = "Toàn bộ văn bản của tài liệu (bằng chứng ngữ cảnh)"
            elif element is not None:
                text = element["text"]
            else:
                text = None
            evidence.append(
                {
                    **item,
                    "text": text,
                    "reading_order": None if element is None else element["reading_order"],
                }
            )
        role = {
            str(ref.get("object_id")): ref.get("support_role") for ref in live.get("evidence") or []
        }
        for item in evidence:
            item["support_role"] = role.get(str(item.get("object_id")))
        names = self._asset_names(organization_id, [str(requirement.get("root_run_id") or "")])
        return {
            **{
                key: requirement.get(key)
                for key in (
                    "requirement_id",
                    "artifact_id",
                    "artifact_kind",
                    "semantic_key",
                    "decision_score_bp",
                    "support_coverage_bp",
                    "reason_codes",
                    "asset_id",
                    "state",
                    "action",
                    "reason",
                    "actor_id",
                    "decided_at",
                    "effect_state",
                    "version",
                )
            },
            "display_name": names.get(asset_id, requirement.get("display_name")),
            "processors": requirement.get("processors") or live.get("processors"),
            "value": _display_value(live.get("value")),
            # e.g. the model's quote and the rule's keyword hits behind the value
            "value_details": _value_extras(live.get("value")),
            "details": live.get("details") or {},
            "evidence": evidence,
        }

    def decide_quality_review(
        self,
        organization_id: str,
        requirement_id: str,
        *,
        action: str,
        reason: str,
        actor_id: str,
    ) -> dict[str, Any]:
        runtime = self._require_quality()
        try:
            return dict(
                runtime.reviews.decide(
                    organization_id,
                    requirement_id,
                    action=action,
                    reason=reason,
                    actor_id=actor_id,
                )
            )
        except KeyError as exc:
            raise self._fail("L2-M08-REQUIREMENT-NOT-FOUND", 404) from exc
        except ValueError as exc:
            raise self._fail(str(exc)) from exc
        except Exception as exc:
            code = str(exc) if str(exc).startswith("L2-") else type(exc).__name__
            if code in _MESSAGES:
                raise self._fail(code, 409) from exc
            raise

    def reconcile_quality_review(self, organization_id: str, requirement_id: str) -> dict[str, Any]:
        runtime = self._require_quality()
        try:
            return dict(runtime.reviews.reconcile(organization_id, requirement_id))
        except KeyError as exc:
            raise self._fail("L2-M08-REQUIREMENT-NOT-FOUND", 404) from exc


__all__ = ["QualityReviewViews"]
