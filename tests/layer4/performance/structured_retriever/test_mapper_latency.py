from __future__ import annotations

import time
from collections.abc import Callable

import pytest

from data_platform.layer4.structured_retriever.domain.canonicalization import page_hit_identity


@pytest.mark.performance
def test_locked_100_hit_identity_mapping_is_bounded(
    record_property: Callable[[str, object], None],
) -> None:
    samples: list[float] = []
    for _ in range(20):
        started = time.perf_counter_ns()
        values = [
            page_hit_identity(
                item_kind="CURATED_RECORD",
                item_id=f"item-{index:03d}",
                membership_id="manifest:1",
                artifact_checksum="a" * 64,
            )
            for index in range(100)
        ]
        samples.append((time.perf_counter_ns() - started) / 1_000_000)
        assert len(values) == len(set(values)) == 100
    ordered = sorted(samples)
    p50 = ordered[len(ordered) // 2]
    p95 = ordered[int(len(ordered) * 0.95) - 1]
    record_property("p50_ms", round(p50, 4))
    record_property("p95_ms", round(p95, 4))
    record_property("items", 100)
    record_property("port_calls", 0)
    record_property("pages", 0)
    assert p50 < 50 and p95 < 100
