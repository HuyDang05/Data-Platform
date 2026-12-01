"""A fake clock proves that warm-up and connection teardown do not enter measured time."""

import asyncio
from types import SimpleNamespace

import pytest
from tests.performance import test_api_measurements as measurements


def test_throughput_clock_excludes_twenty_warmups_and_client_teardown(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = SimpleNamespace(value=0.0)

    class Client:
        def __init__(self, **kwargs: object) -> None:
            pass

        async def __aenter__(self) -> "Client":
            return self

        async def __aexit__(self, *args: object) -> None:
            clock.value += 100

        async def get(self, path: str) -> SimpleNamespace:
            clock.value += 1
            return SimpleNamespace(status_code=200, raise_for_status=lambda: None)

    monkeypatch.setattr(
        measurements,
        "time",
        SimpleNamespace(
            perf_counter=lambda: clock.value, perf_counter_ns=lambda: int(clock.value * 1e9)
        ),
    )
    monkeypatch.setattr(measurements.httpx, "AsyncClient", Client)
    runtime = SimpleNamespace(base_url="http://unused.invalid", headers={})
    rows, elapsed = asyncio.run(measurements.load(runtime, 1, 3, 1))
    assert len(rows) == 3
    assert elapsed == 3
    assert clock.value == 123  # 20 warm-up + 3 measured + 100 teardown.
    assert all(row["duration_ms"] == 1000 for row in rows)
