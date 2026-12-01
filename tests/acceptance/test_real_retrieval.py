"""Read-only L3 evaluation. No reset, source write, or environment-file loading."""

import json
import os
import statistics
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from tests.reporting.catalog import write_csv
from tests.support.metrics import bootstrap_mean, latency_ms, retrieval
from tests.support.services import validate_local_url

from data_platform.layer4_access.m01_unified_access.public.v1 import GovernedKnowledgeResponseV1

pytestmark = [pytest.mark.acceptance]


@pytest.fixture
def real_corpus() -> tuple[dict, str, dict]:
    if os.getenv("DP_TEST_ENABLE_REAL_LANE") != "1":
        pytest.skip("BLOCKED: L3 chưa được bật rõ ràng")
    path = Path("tests/data/retrieval-gold-v1.json")
    if not path.exists():
        pytest.skip("BLOCKED: thiếu dữ liệu vàng DS-05")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["approved"] and len(data["queries"]) >= 26
    target = os.getenv("DP_TEST_ACCEPTANCE_URL", "")
    if not target:
        pytest.skip("BLOCKED: cần DP_TEST_ACCEPTANCE_URL của API phát triển đã chuẩn bị dữ liệu")
    validate_local_url(target, database=False)
    headers = {
        "X-Principal-ID": os.getenv("DP_TEST_PRINCIPAL_ID", "test-reviewer"),
        "X-Roles": "OPERATOR",
    }
    return data, target.rstrip("/"), headers


@pytest.mark.tc("TC-QUAL-003", "TC-PERF-003")
@pytest.mark.req("FR-13", "NFR-06")
def test_retrieval_abc_against_approved_real_gold(real_corpus: tuple) -> None:
    gold, target, headers = real_corpus
    raw, aggregates, latencies = [], [], []
    with httpx.Client(base_url=target, headers=headers, timeout=35) as client:
        for mode in ("A", "B", "C"):
            mode_scores, samples = [], []
            for query in gold["queries"]:
                # Owner-approved request payloads bind real scopes, corpus and profile.
                if mode not in query.get("requests_by_mode", {}):
                    pytest.skip(
                        "BLOCKED: DS-05 cần requests_by_mode A/B/C cho đúng scope và snapshot"
                    )
                body = dict(query["requests_by_mode"][mode])
                selector = body.get("snapshot_selector", {})
                if selector.get("mode") != "PINNED" or not selector.get("pins"):
                    pytest.skip("BLOCKED: DS-05 requests must pin the approved manifest versions")
                expected_pins = {pin["scope_key"]: pin for pin in selector["pins"]}
                for iteration in range(5):
                    body.update(
                        request_id=str(uuid4()),
                        correlation_id=str(uuid4()),
                        deadline=(datetime.now(UTC) + timedelta(seconds=30)).isoformat(),
                    )
                    started = time.perf_counter_ns()
                    response = client.post("/api/management/v1/knowledge/query", json=body)
                    duration = (time.perf_counter_ns() - started) / 1e6
                    response.raise_for_status()
                    governed = GovernedKnowledgeResponseV1.model_validate(response.json())
                    assert set(expected_pins) == {b.scope_key for b in governed.snapshot_bindings}
                    for binding in governed.snapshot_bindings:
                        pin = expected_pins[binding.scope_key]
                        assert (
                            binding.manifest_id,
                            binding.manifest_version,
                            binding.manifest_checksum,
                        ) == (pin["manifest_id"], pin["manifest_version"], pin["manifest_checksum"])
                    ranked = [r.result_id for r in governed.results]
                    score = retrieval(ranked, set(query["relevant_ids"]))
                    samples.append(duration)
                    raw.append(
                        dict(
                            mode=mode,
                            query_id=query["query_id"],
                            iteration=iteration,
                            duration_ms=duration,
                            ranked_ids=json.dumps(ranked),
                            relevant_count=len(query["relevant_ids"]),
                            **score,
                        )
                    )
                    if iteration == 0:
                        mode_scores.append(score)
            for metric in ("success@1", "success@5", "success@10", "mrr", "ndcg@10"):
                values = [row[metric] for row in mode_scores]
                low, high = bootstrap_mean(values)
                aggregates.append(
                    dict(
                        mode=mode,
                        metric=metric,
                        value=statistics.mean(values),
                        ci95_low=low,
                        ci95_high=high,
                        queries=len(values),
                        bootstrap_iterations=10000,
                    )
                )
            latencies.append(dict(mode=mode, **latency_ms(samples), reference_p95_ms=3000))
    destination = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    write_csv(destination / "retrieval_samples.csv", raw)
    write_csv(destination / "retrieval_abc.csv", aggregates)
    write_csv(destination / "knowledge_latency.csv", latencies)
