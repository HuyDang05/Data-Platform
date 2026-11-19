"""Layer 5 projection of the thesis L2-M08 quality workflow.

Readiness/start of the manual run-level gate, quality reports (run, document,
rule), the published accepted-view manifest and the M06 review queue with
APPROVE / REJECT decisions.  Mixed into :class:`Layer2ManagementFacade`.
"""

from __future__ import annotations

from collections import Counter
from typing import Any
from uuid import UUID

from data_platform.layer2.processing_workflow.domain.errors import WorkflowError

from .application import GatewayUnavailable

_TERMINAL = frozenset({"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"})
_ACTIVE = frozenset({"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"})
_QUALITY_NODE = "run:quality"
_MESSAGES = {
    "L2-M08-NOT-CONFIGURED": "M08 chưa được cấu hình trong runtime hiện tại",
    "L2-M08-RUNS-REQUIRED": "Chưa chọn run",
    "L2-M08-RUN-NOT-FOUND": "Không tìm thấy run",
    "L2-M08-NO-DOCUMENTS": "Run không có tài liệu (M08 chỉ kiểm định run tài liệu)",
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
            documents = {
                node.asset_id
                for key, node in nodes.items()
                if key.endswith(":read") and node.target_module == "L2-M03"
            }
            m07 = [
                step for step in entry["m07"] if nodes[step.node_key].activation_mode != "DISABLED"
            ]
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
            if not documents:
                reason = "NO_DOCUMENTS"
            elif not m07:
                reason = "CHUNKING_NOT_CONFIGURED"
            elif m07_succeeded != len(m07):
                reason = "CHUNKING_INCOMPLETE"
            elif m08_state in _ACTIVE:
                reason = "QUALITY_STARTED"
            elif mode is None:
                reason = "RUN_NOT_ELIGIBLE"
            else:
                reason = None
            evaluation = None
            if runtime is not None and m08:
                found = runtime.queries.evaluations_for_run(organization_id, str(run.run_id))
                evaluation = found[-1] if found else None
            items.append(
                {
                    "run_id": str(run.run_id),
                    "root_run_id": str(run.root_run_id),
                    "source_display_name": entry["item"].get("source_display_name")
                    or entry["item"].get("source_id"),
                    "run_state": run.state,
                    "policy_id": entry["policy_id"],
                    "documents": len(documents),
                    "m07_total": len(m07),
                    "m07_succeeded": m07_succeeded,
                    "m08_state": m08_state,
                    "m08_reason": m08[0].terminal_reason_code if m08 else None,
                    "start_mode": mode,
                    "ready": reason is None,
                    "blocking_reason": reason,
                    "evaluation": evaluation,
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
        names = self._m07_asset_names(organization_id)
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
        names = self._m07_asset_names(organization_id)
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
        names = self._m07_asset_names(organization_id)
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
        names = self._m07_asset_names(organization_id)
        rows = runtime.queries.requirements(organization_id)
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
        return {
            "total": len(selected),
            "counts": dict(counts),
            "effects": dict(effects),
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
                | {"display_name": names.get(str(item.get("asset_id")), item.get("display_name"))}
                for item in page
            ],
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
