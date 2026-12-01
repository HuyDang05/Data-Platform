"""Real HTTP measurements: 20 warmups, 100 samples, three independent repetitions."""

import asyncio
import os
import statistics
import time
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
                try:
                    response = await client.get(ENDPOINTS[1])
                    status = response.status_code
                except httpx.HTTPError:
                    status = 0
                rows.append(
                    dict(
                        concurrency=concurrency,
                        repetition=repetition,
                        duration_ms=(time.perf_counter_ns() - started) / 1e6,
                        status=status,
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
    assert all(r["status"] == 200 for r in raw), "Request errors under load; see load_samples.csv"
