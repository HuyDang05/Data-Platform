"""Summarize Celery task durations reported by the worker itself (TC-PERF-004, TC-PERF-007)."""

from __future__ import annotations

import re
import statistics

_MODULE = re.compile(r"^layer(?P<layer>[23])\.(?P<module>m0\d)\.(?P<task>.+)$")


def module_of(task: str) -> str | None:
    """``layer2.m04.process_step`` -> ``L2-M04``; other tasks -> None."""
    match = _MODULE.match(task)
    if match is None:
        return None
    return f"L{match['layer']}-{match['module'].upper()}"


def summarize(
    durations: list[tuple[str, float]],
    *,
    layer: str,
    units: dict[str, int] | None = None,
    unit_name: str = "records",
) -> list[dict]:
    """Per-module task count, median/p95/max/sum seconds and optional units per worker-second.

    ``units`` maps a module to the number of items its tasks processed in total; the rate is
    items divided by the summed task time (throughput of one busy worker).
    """
    grouped: dict[str, dict[str, list[float]]] = {}
    for task, seconds in durations:
        module = module_of(task)
        if module is None or not module.startswith(layer):
            continue
        grouped.setdefault(module, {}).setdefault(task.split(".", 2)[2], []).append(seconds)
    rows = []
    for module in sorted(grouped):
        for task, values in sorted(grouped[module].items()):
            ordered = sorted(values)
            total = sum(values)
            row = dict(
                module=module,
                task=task,
                tasks=len(values),
                median_seconds=round(statistics.median(values), 4),
                p95_seconds=round(ordered[max(0, round(0.95 * (len(ordered) - 1)))], 4),
                max_seconds=round(max(values), 4),
                total_seconds=round(total, 4),
            )
            count = (units or {}).get(module)
            if count is not None and total > 0:
                row[unit_name] = count
                row[f"{unit_name}_per_worker_second"] = round(count / total, 2)
            rows.append(row)
    return rows
