# ruff: noqa: S311
# Fixed-seed PRNG is intentional for statistical resampling, never used for secrets.
"""Metric definitions in KHKT-DP-01."""

import math
import random
import statistics
from collections.abc import Sequence


def classification(tp: int, fp: int, tn: int, fn: int) -> dict:
    if min(tp, fp, tn, fn) < 0:
        raise ValueError("Counts must be nonnegative")
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return dict(
        tp=tp, fp=fp, tn=tn, fn=fn, precision=p, recall=r, f1=2 * p * r / (p + r) if p + r else 0.0
    )


def percentile(values: Sequence[float], q: float) -> float:
    if not values or not 0 <= q <= 1:
        raise ValueError("Invalid samples or percentile")
    v = sorted(values)
    x = (len(v) - 1) * q
    lo, hi = math.floor(x), math.ceil(x)
    return v[lo] + (v[hi] - v[lo]) * (x - lo)


def latency_ms(values: Sequence[float]) -> dict:
    return dict(
        mean=statistics.mean(values),
        std=statistics.pstdev(values),
        p50=percentile(values, 0.5),
        p95=percentile(values, 0.95),
        p99=percentile(values, 0.99),
        max=max(values),
    )


def wilson(successes: int, total: int) -> tuple[float, float]:
    if total <= 0 or not 0 <= successes <= total:
        raise ValueError("Invalid sample")
    z, p = 1.959963984540054, successes / total
    d = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / d
    delta = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return max(0.0, centre - delta), min(1.0, centre + delta)


def retrieval(ranked: Sequence[str], relevant: set[str]) -> dict:
    if not relevant or len(ranked) != len(set(ranked)):
        raise ValueError("Need labels and unique ranked IDs")
    rank = next((i for i, item in enumerate(ranked, 1) if item in relevant), None)
    dcg = sum(1 / math.log2(i + 1) for i, item in enumerate(ranked[:10], 1) if item in relevant)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(10, len(relevant)) + 1))
    return {
        **{f"success@{k}": float(bool(set(ranked[:k]) & relevant)) for k in (1, 5, 10)},
        "mrr": 1 / rank if rank else 0.0,
        "ndcg@10": dcg / ideal,
    }


def bootstrap_mean(values: Sequence[float], seed: int = 20261201, iterations: int = 10000) -> tuple:
    if not values or iterations < 1:
        raise ValueError("Invalid samples")
    rng = random.Random(seed)
    means = [statistics.mean(rng.choices(values, k=len(values))) for _ in range(iterations)]
    return percentile(means, 0.025), percentile(means, 0.975)
