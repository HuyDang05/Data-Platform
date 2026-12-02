"""TC-QUAL-007: metamorphic retrieval - adding 100 unrelated chunks must not hurt R@5 of C.

Relevance is known by construction, not by human labelling: the deterministic corpus assigns
document ``i`` the topic ``TOPICS[i % 6]`` and every query asks for one topic. The source corpus
is materialized through the real M07 -> L3-M02 path (SQLite twin, deterministic test encoder);
A is lexical, B dense and C the Layer 4 reciprocal-rank fusion (same k as L4-M04). The follow-up
corpus adds 100 chunks about unrelated subjects; the relation under test is
``R@5(C, follow-up) >= R@5(C, source) - 0.05`` (plan reference threshold).
"""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from tests.layer3_storage.support.vector_index_support import build_pipeline, synthetic_documents

from data_platform.layer4_access.m04_semantic_retriever.domain.fusion import RRF_K

pytestmark = [pytest.mark.quality, pytest.mark.tc("TC-QUAL-007"), pytest.mark.req("FR-13")]

TOPICS = ("hoàn tiền", "đổi cỡ", "giao hàng", "thu hộ COD", "bảo hành", "khiếu nại")
BASE = 30
NOISE = 100
MAX_DROP = 0.05
NOISE_SUBJECTS = (
    "lịch họp nội bộ phòng nhân sự",
    "bảo trì máy chủ trung tâm dữ liệu",
    "kế hoạch đào tạo kỹ năng mềm",
    "quy định gửi xe tại tòa nhà",
    "thực đơn căng tin hằng tuần",
)


def noise_documents() -> tuple:
    return tuple(
        (
            f"noise-{index:04d}",
            [f"Thông báo {NOISE_SUBJECTS[index % 5]} số {index} tầng {index % 9} năm 2026."],
            "FAQ",
        )
        for index in range(NOISE)
    )


def relevant(topic: str) -> set[str]:
    return {f"asset-{index:04d}" for index in range(BASE) if TOPICS[index % 6] == topic}


def rankings(pipeline, query: str) -> dict[str, list[str]]:  # noqa: ANN001 - test Pipeline
    visibility = pipeline.current("manifest-1", 1, 1)
    lexical = pipeline.search(pipeline.lexical_query(query), visibility, limit=50).hits
    dense = pipeline.search(pipeline.dense_query(query), visibility, limit=50).hits
    asset = {hit.chunk_id: hit.asset_id for hit in (*lexical, *dense)}
    fused: dict[str, float] = {}
    for hits in (lexical, dense):
        for rank, hit in enumerate(hits, 1):  # identical formula to reciprocal_rank_fuse
            fused[hit.chunk_id] = fused.get(hit.chunk_id, 0.0) + 1.0 / (RRF_K + rank)
    order = sorted(fused, key=lambda chunk: (-fused[chunk], chunk))
    return {
        "A": [hit.asset_id for hit in lexical],
        "B": [hit.asset_id for hit in dense],
        "C": [asset[chunk] for chunk in order],
    }


def evaluate(pipeline) -> dict[str, dict[str, float]]:  # noqa: ANN001 - test Pipeline
    totals = {mode: {"success_at_5": 0.0, "mrr": 0.0} for mode in "ABC"}
    for topic in TOPICS:
        wanted = relevant(topic)
        for mode, ranked in rankings(pipeline, topic).items():
            totals[mode]["success_at_5"] += any(a in wanted for a in ranked[:5])
            first = next((i for i, a in enumerate(ranked, 1) if a in wanted), None)
            totals[mode]["mrr"] += 0.0 if first is None else 1.0 / first
    return {
        mode: {key: round(value / len(TOPICS), 4) for key, value in metrics.items()}
        for mode, metrics in totals.items()
    }


def materialized(documents: tuple):  # noqa: ANN201 - test Pipeline
    pipeline = build_pipeline(documents)
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    return pipeline


def test_unrelated_chunks_do_not_reduce_hybrid_recall_at_5() -> None:
    base = synthetic_documents(BASE)
    source = evaluate(materialized(base))
    follow_up = evaluate(materialized(base + noise_documents()))
    result = {
        "corpus": {"source_chunks": BASE, "noise_chunks": NOISE, "queries": len(TOPICS)},
        "relevance": "by construction: document i has topic TOPICS[i % 6]",
        "encoder": "deterministic test encoder (Dense1024); real bge-m3 runs in lane L3",
        "source": source,
        "follow_up": follow_up,
        "drop_success_at_5": {
            mode: round(source[mode]["success_at_5"] - follow_up[mode]["success_at_5"], 4)
            for mode in "ABC"
        },
        "threshold": MAX_DROP,
    }
    metrics = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    metrics.mkdir(parents=True, exist_ok=True)
    (metrics / "metamorphic_retrieval.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    assert source["C"]["success_at_5"] > 0, result
    assert result["drop_success_at_5"]["C"] <= MAX_DROP, result
