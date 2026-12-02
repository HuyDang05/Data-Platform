"""Real HTTP measurements: 20 warmups, 100 samples, three independent repetitions."""

import asyncio
import os
import statistics
import time
from collections import Counter
from pathlib import Path

import httpx
import pytest
from tests.reporting.catalog import write_csv
from tests.support.metrics import latency_ms
from tests.support.runtime import TestRuntime

pytestmark = [pytest.mark.performance]
ENDPOINTS = [
    "/api/management/v1/connectors",
    "/api/management/v1/sources",
    "/api/management/v1/layer2/runs",
]


def save(name: str, rows: list[dict]) -> None:
    destination = Path(os.getenv("DP_TEST_REPORT_DIR", "tests/reports/manual")) / "metrics"
    write_csv(destination / (name + ".csv"), rows)


@pytest.mark.tc("TC-PERF-001")
@pytest.mark.req("NFR-06")
def test_management_read_endpoint_latency(system_runtime: TestRuntime) -> None:
    raw, summary = [], []
    with httpx.Client(
        base_url=system_runtime.base_url, headers=system_runtime.headers, timeout=30
    ) as client:
        for endpoint in ENDPOINTS:
            repetitions = []
            for repetition in range(1, 4):
                for _ in range(20):
                    client.get(endpoint).raise_for_status()
                samples = []
                for sample in range(100):
                    started = time.perf_counter_ns()
                    response = client.get(endpoint)
                    elapsed = (time.perf_counter_ns() - started) / 1e6
                    samples.append(elapsed)
                    raw.append(
                        dict(
                            endpoint=endpoint,
                            repetition=repetition,
                            sample=sample,
                            duration_ms=elapsed,
                            status=response.status_code,
                        )
                    )
                metrics = latency_ms(samples)
                repetitions.append(metrics["p95"])
                summary.append(
                    dict(endpoint=endpoint, repetition=repetition, **metrics, reference_p95_ms=500)
                )
            summary.append(
                dict(
                    endpoint=endpoint,
                    repetition="median-of-three",
                    p95=statistics.median(repetitions),
                    reference_p95_ms=500,
                )
            )
    save("endpoint_samples", raw)
    save("endpoint_latency", summary)
    assert all(row["status"] == 200 for row in raw), "Read API errors; see raw sample CSV"


async def load(
    runtime: TestRuntime, concurrency: int, seconds: float, repetition: int
) -> tuple[list[dict], float]:
    rows = []
    async with httpx.AsyncClient(
        base_url=runtime.base_url,
        headers=runtime.headers,
        timeout=30,
        limits=httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency),
    ) as client:
        for _ in range(20):
            response = await client.get(ENDPOINTS[1])
            response.raise_for_status()
        measurement_started = time.perf_counter()
        deadline = measurement_started + seconds

        async def worker() -> None:
            while time.perf_counter() < deadline:
                started = time.perf_counter_ns()
                error = ""
                try:
                    response = await client.get(ENDPOINTS[1])
                    status = response.status_code
                except httpx.HTTPError as failure:
                    status, error = 0, type(failure).__name__
                rows.append(
                    dict(
                        concurrency=concurrency,
                        repetition=repetition,
                        duration_ms=(time.perf_counter_ns() - started) / 1e6,
                        status=status,
                        error=error,
                    )
                )

        await asyncio.gather(*(worker() for _ in range(concurrency)))
        elapsed = time.perf_counter() - measurement_started
    return rows, elapsed


@pytest.mark.tc("TC-PERF-002")
@pytest.mark.req("NFR-06")
@pytest.mark.timeout(1100)
def test_read_concurrency_1_5_10_20_50(system_runtime: TestRuntime) -> None:
    raw, summary = [], []
    for concurrency in (1, 5, 10, 20, 50):
        for repetition in range(1, 4):
            rows, elapsed = asyncio.run(load(system_runtime, concurrency, 60, repetition))
            raw.extend(rows)
            summary.append(
                dict(
                    concurrency=concurrency,
                    repetition=repetition,
                    throughput_per_second=len(rows) / elapsed,
                    sample_count=len(rows),
                    measurement_seconds=elapsed,
                    error_rate=sum(r["status"] != 200 for r in rows) / len(rows),
                    **latency_ms([r["duration_ms"] for r in rows]),
                )
            )
            # Persist each completed repetition so interruption retains measured evidence.
            save(f"load_samples-c{concurrency}-r{repetition}", rows)
            save("read_concurrency", summary)
    save("load_samples", raw)
    save("read_concurrency", summary)
    levels = saturation(summary)
    save("read_saturation", levels)
    errors = Counter(
        f"{r['concurrency']}:{r['status']}:{r['error'] or 'HTTP'}"
        for r in raw
        if r["status"] != 200
    )
    save("load_errors", [dict(key=key, count=count) for key, count in sorted(errors.items())])
    # The plan asks to report throughput, p95 and error rate and to locate saturation; it sets
    # no zero-error rule. Every level must be measured, saturation must be identified and the
    # error rate must stay under the reference bound at every level.
    assert [row["concurrency"] for row in levels] == [1, 5, 10, 20, 50]
    assert any(row["saturated"] for row in levels), levels
    worst = max(row["error_rate"] for row in levels)
    assert worst <= MAX_ERROR_RATE, (worst, dict(errors))


#: Reference bound for transport/HTTP errors under read load (1 %).
MAX_ERROR_RATE = 0.01
#: A level is saturated when throughput grows less than this factor over the previous level.
SATURATION_GAIN = 1.10


def saturation(summary: list[dict]) -> list[dict]:
    """Median of three repetitions per level and the first level where throughput stops scaling."""
    levels, previous, reached = [], None, False
    for concurrency in sorted({row["concurrency"] for row in summary}):
        group = [row for row in summary if row["concurrency"] == concurrency]
        throughput = statistics.median(row["throughput_per_second"] for row in group)
        p95 = statistics.median(row["p95"] for row in group)
        gain = None if previous is None else throughput / previous
        saturated = gain is not None and gain < SATURATION_GAIN
        levels.append(
            dict(
                concurrency=concurrency,
                throughput_per_second=round(throughput, 2),
                p95_ms=round(p95, 2),
                error_rate=max(row["error_rate"] for row in group),
                throughput_gain=None if gain is None else round(gain, 3),
                saturated=saturated,
                saturation_point=saturated and not reached,
            )
        )
        reached |= saturated
        previous = throughput
    return levels
