"""Layer 5 projection of L2-M07 (chunking & embedding) results.

Safe operator views only: chunk text, source lines and citations are shown to
the authorized organization; vectors and lexical term tables never cross this
boundary.  Mixed into :class:`Layer2ManagementFacade`.
"""

from __future__ import annotations

from collections import Counter
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.domain.errors import WorkflowError
from data_platform.layer2_processing.m07_chunking_embedding.public.v1.pipeline import (
    ChunkSearchRequestV1,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_capabilities import (
    REASON_MESSAGES_VI,
)

_TERMINAL = frozenset({"SUCCEEDED", "FAILED", "CANCELLED", "QUARANTINED"})
_FAILED = frozenset({"FAILED", "QUARANTINED", "BLOCKED", "CANCELLED"})


class ChunkingEmbeddingViews:
    _chunking: Any
    _workflow: Any
    _dispatch_run: Any

    def _m06_runs(self, organization_id: str) -> list[dict[str, Any]]:  # pragma: no cover
        raise NotImplementedError

    # -- helpers ------------------------------------------------------------------
    def _require_chunking(self) -> Any:
        if self._chunking is None:
            raise GatewayUnavailable(
                "L2-M07-NOT-CONFIGURED", REASON_MESSAGES_VI["L2-M07-NOT-CONFIGURED"], 503
            )
        return self._chunking

    def _m07_asset_names(self, organization_id: str) -> dict[str, str]:
        names: dict[str, str] = {}
        for entry in self._m06_runs(organization_id):
            for asset_id, value in entry["assets"].items():
                names.setdefault(str(asset_id), str(value.get("display_name") or asset_id))
        return names

    @staticmethod
    def _document_nodes(entry: dict[str, Any]) -> set[str]:
        return {
            node.asset_id
            for key, node in entry["nodes"].items()
            if key.endswith(":read") and node.target_module == "L2-M03"
        }

    # -- readiness / start ----------------------------------------------------------
    def chunking_embedding_readiness(self, organization_id: str) -> dict[str, Any]:
        runtime = self._chunking
        items: list[dict[str, Any]] = []
        for entry in self._m06_runs(organization_id):
            run, nodes = entry["run"], entry["nodes"]
            documents = self._document_nodes(entry)
            m06 = [step for step in entry["m06"] if nodes[step.node_key].asset_id in documents]
            m07 = [step for step in entry["m07"] if nodes[step.node_key].asset_id in documents]
            activation = {nodes[step.node_key].activation_mode for step in m07}
            m06_succeeded = sum(step.state == "SUCCEEDED" for step in m06)
            m07_succeeded = sum(step.state == "SUCCEEDED" for step in m07)
            m07_active = sum(
                step.state in {"READY", "DISPATCHED", "RUNNING", "RETRY_WAIT"} for step in m07
            )
            terminal = run.state in _TERMINAL
            mode = (
                "OPEN_GATE"
                if activation == {"MANUAL"} and run.state == "RUNNING"
                else "EXTEND_RUN"
                if "DISABLED" in activation and terminal
                else "RERUN_M07"
                if activation == {"MANUAL"} and terminal
                else None
            )
            if not documents:
                reason = "NO_DOCUMENTS"
            elif not m06:
                reason = "SEMANTIC_ENRICHMENT_NOT_CONFIGURED"
            elif m06_succeeded != len(m06):
                reason = "SEMANTIC_ENRICHMENT_INCOMPLETE"
            elif m07_active:
                reason = "CHUNKING_STARTED"
            elif m07 and m07_succeeded == len(m07) and mode != "RERUN_M07":
                reason = "CHUNKING_COMPLETED"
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
                    "documents": len(documents),
                    "m06_total": len(m06),
                    "m06_succeeded": m06_succeeded,
                    "m07_total": len(m07),
                    "m07_succeeded": m07_succeeded,
                    "start_mode": mode,
                    "ready": reason is None,
                    "blocking_reason": reason,
                }
            )
        policy: dict[str, Any] | None = None
        profiles: dict[str, Any] | None = None
        if runtime is not None:
            pinned = runtime.pinned_inputs(organization_id)
            document = pinned["policy"]
            policy = {
                "policy_id": document.get("policy_id"),
                "version": document.get("version"),
                "checksum": pinned["chunk_policy_ref"].checksum,
                "input_mode": pinned["input_mode"],
                "asset_scope": pinned["asset_scope"],
                "chunk": document.get("chunk"),
                "tokenizer": (document.get("tokenizer") or {}).get("id"),
                "analyzer_root": pinned["embedding_profile_ref"].checksum,
                "synonym_groups": len((document.get("lexical") or {}).get("synonyms", ())),
                "masking": [
                    item["code"] for item in (document.get("masking") or {}).get("patterns", ())
                ],
            }
            profiles = runtime.profiles()
        return {
            "available": runtime is not None
            and getattr(self._workflow, "start_chunking_embedding", None) is not None,
            "policy": policy,
            "profiles": profiles,
            "items": items,
            "ready_sources": sum(bool(item["ready"]) for item in items),
        }

    def start_chunking_embedding(
        self, organization_id: str, run_ids: tuple[str, ...]
    ) -> dict[str, Any]:
        self._require_chunking()
        start = getattr(self._workflow, "start_chunking_embedding", None)
        if start is None:
            raise GatewayUnavailable(
                "L2-M07-NOT-CONFIGURED", REASON_MESSAGES_VI["L2-M07-NOT-CONFIGURED"], 503
            )
        try:
            outcome = start(organization_id, tuple(UUID(item) for item in run_ids))
        except (ValueError, WorkflowError) as exc:
            code = exc.code if isinstance(exc, WorkflowError) else "L2-M07-INVALID-RUN-ID"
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

    # -- progress -----------------------------------------------------------------
    def chunking_embedding_progress(self, organization_id: str) -> dict[str, Any]:
        runtime = self._require_chunking()
        runs: list[dict[str, Any]] = []
        effect_keys: dict[str, str] = {}
        for entry in self._m06_runs(organization_id):
            nodes = entry["nodes"]
            m07 = [
                step for step in entry["m07"] if nodes[step.node_key].activation_mode != "DISABLED"
            ]
            if not m07 or all(step.state == "PENDING" for step in m07):
                continue
            step_items = []
            for step in m07:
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
        effects = runtime.results.effects(organization_id, tuple(effect_keys.values()))
        overall: Counter[str] = Counter()
        totals: Counter[str] = Counter()
        for run_item in runs:
            summary: Counter[str] = Counter()
            for step_item in run_item["steps"]:
                effect = effects.get(effect_keys.get(step_item["step_run_id"], ""))
                result = (effect or {}).get("summary", {}) if isinstance(effect, dict) else {}
                step_item["chunks"] = result.get("chunks")
                step_item["excluded"] = result.get("excluded")
                step_item["tokens"] = result.get("tokens")
                step_item["chunk_set_id"] = ((effect or {}).get("result") or {}).get("chunk_set_id")
                for key in (
                    "chunks",
                    "excluded",
                    "tokens",
                    "under_min",
                    "masked",
                    "semantic_artifacts",
                ):
                    totals[key] += int(result.get(key, 0) or 0)
                state = step_item["state"]
                bucket = (
                    "succeeded"
                    if state == "SUCCEEDED"
                    else "running"
                    if state == "RUNNING"
                    else "failed"
                    if state in _FAILED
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
            "totals": dict(totals),
            "embedding_sets": runtime.results.embedding_sets(organization_id),
            "runs": runs,
        }

    # -- results --------------------------------------------------------------------
    def _current_documents(self, organization_id: str) -> list[dict[str, Any]]:
        runtime = self._require_chunking()
        pointers = runtime.results.current_documents(organization_id)
        sets = runtime.results.chunk_sets(
            organization_id, sorted({str(value["chunk_set_id"]) for value in pointers.values()})
        )
        names = self._m07_asset_names(organization_id)
        documents: list[dict[str, Any]] = []
        for pointer in pointers.values():
            row = sets.get(str(pointer["chunk_set_id"])) or {}
            summary = row.get("summary") or {}
            labels = ((row.get("documents") or [{}])[0] or {}).get("labels") or {}
            asset_id = pointer.get("asset_id")
            documents.append(
                {
                    "asset_id": asset_id,
                    "display_name": names.get(str(asset_id), asset_id or pointer.get("output_id")),
                    "chunk_set_id": pointer["chunk_set_id"],
                    "chunks": summary.get("chunks", len(row.get("chunk_ids", []))),
                    "excluded": summary.get("excluded", 0),
                    "tokens": summary.get("tokens", 0),
                    "under_min": summary.get("under_min", 0),
                    "masked": summary.get("masked", 0),
                    "elements": summary.get("elements", 0),
                    "header_dependencies": summary.get("header_dependencies", 0),
                    "input_mode": row.get("input_mode"),
                    "labels": labels,
                    "coverage": ((row.get("manifest") or {}).get("coverage")),
                }
            )
        documents.sort(key=lambda item: str(item["display_name"]).casefold())
        return documents

    def chunking_embedding_summary(self, organization_id: str) -> dict[str, Any]:
        runtime = self._require_chunking()
        documents = self._current_documents(organization_id)
        chunk_counts = Counter(int(item["chunks"] or 0) for item in documents)
        return {
            "documents": len(documents),
            "chunks": sum(int(item["chunks"] or 0) for item in documents),
            "excluded": sum(int(item["excluded"] or 0) for item in documents),
            "tokens": sum(int(item["tokens"] or 0) for item in documents),
            "under_min": sum(int(item["under_min"] or 0) for item in documents),
            "masked": sum(int(item["masked"] or 0) for item in documents),
            "with_context": sum(1 for item in documents if item["header_dependencies"]),
            "chunks_per_document": {str(key): value for key, value in sorted(chunk_counts.items())},
            "stored": runtime.results.counts(organization_id),
            "embedding_sets": runtime.results.embedding_sets(organization_id),
            "profiles": runtime.profiles(),
        }

    def chunking_embedding_documents(
        self, organization_id: str, *, q: str | None = None, offset: int = 0, limit: int = 25
    ) -> dict[str, Any]:
        documents = self._current_documents(organization_id)
        if q:
            needle = q.casefold()
            documents = [
                item for item in documents if needle in str(item["display_name"]).casefold()
            ]
        window = documents[offset : offset + limit]
        return {
            "items": window,
            "total": len(documents),
            "next_offset": offset + limit if offset + limit < len(documents) else None,
        }

    def chunking_embedding_chunk_set(
        self, organization_id: str, chunk_set_id: str
    ) -> dict[str, Any]:
        runtime = self._require_chunking()
        row = runtime.results.chunk_sets(organization_id, (chunk_set_id,)).get(chunk_set_id)
        if row is None:
            raise GatewayUnavailable(
                "L2-M07-CHUNK-NOT-FOUND", REASON_MESSAGES_VI["L2-M07-CHUNK-NOT-FOUND"], 404
            )
        chunks = {
            key: {
                name: value
                for name, value in item.items()
                if name not in {"contract", "citation_segments"}
            }
            for key, item in runtime.results.chunks(
                organization_id, tuple(row.get("chunk_ids", ())), full=True
            ).items()
        }
        names = self._m07_asset_names(organization_id)
        document = (row.get("documents") or [{}])[0] or {}
        return {
            "chunk_set_id": chunk_set_id,
            "display_name": names.get(str(document.get("asset_id")), document.get("asset_id")),
            "asset_id": document.get("asset_id"),
            "input_mode": row.get("input_mode"),
            "labels": document.get("labels"),
            "summary": row.get("summary"),
            "manifest": {
                key: (row.get("manifest") or {}).get(key)
                for key in ("collection_root", "chunk_count", "coverage", "state", "source_roots")
            },
            "chunks": [chunks[item] for item in row.get("chunk_ids", ()) if item in chunks],
            "exclusions": runtime.results.exclusions(organization_id, chunk_set_id),
        }

    def chunking_embedding_chunk(self, organization_id: str, chunk_id: str) -> dict[str, Any]:
        runtime = self._require_chunking()
        found = runtime.results.chunks(organization_id, (chunk_id,), full=True).get(chunk_id)
        if found is None:
            raise GatewayUnavailable(
                "L2-M07-CHUNK-NOT-FOUND", REASON_MESSAGES_VI["L2-M07-CHUNK-NOT-FOUND"], 404
            )
        names = self._m07_asset_names(organization_id)
        asset_id = (found.get("document") or {}).get("asset_id")
        return {**found, "display_name": names.get(str(asset_id), asset_id)}

    def build_chunking_embedding_sets(self, organization_id: str) -> dict[str, Any]:
        runtime = self._require_chunking()
        return dict(runtime.build_embedding_sets(organization_id))

    def search_chunks(
        self, organization_id: str, query: str, *, mode: str = "LEXICAL", limit: int = 10
    ) -> dict[str, Any]:
        runtime = self._require_chunking()
        try:
            request = ChunkSearchRequestV1.model_validate(
                {"organization_id": organization_id, "query": query, "mode": mode, "limit": limit}
            )
        except ValueError as exc:
            raise GatewayUnavailable(
                "L2-M07-INVALID-REQUEST", REASON_MESSAGES_VI["L2-M07-INVALID-REQUEST"], 422
            ) from exc
        result = runtime.search(request)
        chunks = runtime.results.chunks(organization_id, tuple(hit.chunk_id for hit in result.hits))
        names = self._m07_asset_names(organization_id)
        hits = []
        for hit in result.hits:
            chunk = chunks.get(hit.chunk_id) or {}
            asset_id = (chunk.get("document") or {}).get("asset_id")
            hits.append(
                {
                    **hit.model_dump(mode="json"),
                    "display_name": names.get(str(asset_id), asset_id),
                    "asset_id": asset_id,
                    "line_range": chunk.get("line_range"),
                    "labels": chunk.get("labels"),
                    "text": chunk.get("text"),
                    "token_count": chunk.get("token_count"),
                }
            )
        return {
            "query": result.query,
            "mode": result.mode,
            "available_modes": list(result.available_modes),
            "reason": result.reason,
            "reason_message": None if result.reason is None else _SEARCH_REASONS.get(result.reason),
            "unknown_terms": list(result.unknown_terms),
            "hits": hits,
        }


_SEARCH_REASONS = {
    "LEXICAL_INDEX_NOT_BUILT": "Chưa dựng chỉ mục LEXICAL; hãy chạy M07 hoặc bấm “Dựng chỉ mục”.",
    "LEXICAL_INDEX_STALE": "Chỉ mục LEXICAL dựng từ bộ phân tích cũ; hãy dựng lại chỉ mục.",
    "DENSE_PROFILE_NOT_CONFIGURED": "Chưa cấu hình model embedding theo nghĩa (bge-m3).",
    "DENSE_INDEX_NOT_BUILT": (
        "Model bge-m3 đã sẵn sàng nhưng chưa có chỉ mục theo nghĩa; hãy bấm “Dựng lại chỉ mục”."
    ),
    "DENSE_INDEX_STALE": (
        "Chỉ mục theo nghĩa được dựng bằng profile model khác; hãy bấm “Dựng lại chỉ mục”."
    ),
}


__all__ = ["ChunkingEmbeddingViews"]
