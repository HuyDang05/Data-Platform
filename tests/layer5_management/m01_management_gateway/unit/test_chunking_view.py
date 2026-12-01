from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.chunking_view import (
    ChunkingEmbeddingViews,
)
from tests.layer2_processing.m07_chunking_embedding.unit.pipeline_fixtures import (
    ORG,
    FakeDocument,
    runtime_for,
    step_command,
)


def _node(asset_id: str, module: str, mode: str) -> Any:
    return SimpleNamespace(asset_id=asset_id, target_module=module, activation_mode=mode)


def _step(key: str, state: str, effect: str = "") -> Any:
    return SimpleNamespace(
        node_key=key,
        state=state,
        step_run_id=UUID(int=abs(hash(key)) % 10**12),
        attempt=1,
        terminal_reason_code=None,
        semantic_effect_key=effect,
    )


class _Views(ChunkingEmbeddingViews):
    def __init__(self, runtime: Any, entries: list[dict[str, Any]]) -> None:
        self._chunking = runtime
        self._workflow = SimpleNamespace(
            start_chunking_embedding=lambda organization_id, run_ids: SimpleNamespace(
                cohort_id="c",
                run_ids=run_ids,
                extended=(),
                dispatched_steps=1,
                outcome="STARTED",
            )
        )
        self._dispatch_run = None
        self._entries = entries

    def _m06_runs(self, organization_id: str) -> list[dict[str, Any]]:
        return self._entries


def _entry(m07_state: str, effect: str = "", *, embedding_mode: str = "MANUAL") -> dict[str, Any]:
    nodes = {
        "asset-size:read": _node("asset-size", "L2-M03", "ALWAYS"),
        "asset-size:semantics": _node("asset-size", "L2-M06", "MANUAL"),
        "asset-size:embedding": _node("asset-size", "L2-M07", embedding_mode),
    }
    return {
        "run": SimpleNamespace(run_id=UUID(int=9), state="RUNNING"),
        "item": {"source_id": "pdf", "source_display_name": "Tài liệu PDF"},
        "policy_id": "thesis-m01-m07-v1",
        "nodes": nodes,
        "m05": [],
        "m06": [_step("asset-size:semantics", "SUCCEEDED")],
        "m07": [_step("asset-size:embedding", m07_state, effect)],
        "assets": {"asset-size": {"display_name": "QH-DOC-0030_size_exchange.pdf"}},
    }


@pytest.mark.unit
def test_readiness_progress_documents_and_search_projection() -> None:
    document = FakeDocument(
        1,
        ["Tiếp nhận hồ sơ QH-TKT-2026-000026.", "Khách muốn đổi sang cỡ khác."],
        "asset-size",
        topics=[("SIZE_EXCHANGE", "ACCEPTED")],
    )
    runtime, _, _ = runtime_for([document])
    command = step_command(runtime, document)
    views = _Views(runtime, [_entry("PENDING")])

    readiness = views.chunking_embedding_readiness(ORG)
    assert readiness["available"] is True
    (item,) = readiness["items"]
    assert (item["start_mode"], item["ready"], item["documents"]) == ("OPEN_GATE", True, 1)
    assert readiness["policy"]["input_mode"] == "SEMANTIC_TEXT"
    assert readiness["policy"]["asset_scope"] == "DOCUMENTS_ONLY"
    assert views.start_chunking_embedding(ORG, (str(UUID(int=9)),))["outcome"] == "STARTED"

    runtime.execute(command)
    runtime.build_embedding_sets(ORG)
    views._entries = [_entry("SUCCEEDED", command.effect_key)]

    progress = views.chunking_embedding_progress(ORG)
    assert progress["state"] == "SUCCEEDED" and progress["totals"]["chunks"] == 1
    assert progress["embedding_sets"]["LEXICAL"]["representation"] == "SPARSE_BM25"
    summary = views.chunking_embedding_summary(ORG)
    assert summary["documents"] == 1 and summary["chunks"] == 1
    assert summary["with_context"] == 1
    documents = views.chunking_embedding_documents(ORG, q="size")
    (row,) = documents["items"]
    assert row["display_name"] == "QH-DOC-0030_size_exchange.pdf"
    detail = views.chunking_embedding_chunk_set(ORG, row["chunk_set_id"])
    (chunk,) = detail["chunks"]
    full = views.chunking_embedding_chunk(ORG, chunk["chunk_id"])
    assert full["lines"][0]["line_number"] == 1
    assert "lexical" not in full and "vector" not in str(full.keys())
    hits = views.search_chunks(ORG, "doi size")
    assert hits["hits"][0]["display_name"] == "QH-DOC-0030_size_exchange.pdf"
    assert hits["hits"][0]["line_range"] == [1, 2]
    dense = views.search_chunks(ORG, "doi size", mode="DENSE")
    assert dense["reason"] == "DENSE_PROFILE_NOT_CONFIGURED" and dense["reason_message"]


@pytest.mark.unit
def test_unconfigured_runtime_and_bad_requests_are_explicit() -> None:
    views = _Views(None, [])
    assert views.chunking_embedding_readiness(ORG)["available"] is False
    with pytest.raises(GatewayUnavailable) as missing:
        views.chunking_embedding_summary(ORG)
    assert missing.value.status_code == 503
    runtime, _, _ = runtime_for([])
    with pytest.raises(GatewayUnavailable) as invalid:
        _Views(runtime, []).search_chunks(ORG, "x", mode="OTHER")
    assert invalid.value.status_code == 422
