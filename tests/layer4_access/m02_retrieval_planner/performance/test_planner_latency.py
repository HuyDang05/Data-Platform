# ruff: noqa: ANN001

import statistics
import time

from data_platform.layer4_access import build_retrieval_planner
from data_platform.layer4_access.m02_retrieval_planner.domain.budgets import PlanningBudget


def test_locked_maximum_multiscope_fixture_reports_candidate_latency(request_factory) -> None:
    locked_sixteen_step_budget = PlanningBudget(remaining_deadline_ms=1600).allocate(
        ("STRUCTURED",) * 16
    )
    assert len(locked_sixteen_step_budget) == 16
    request = request_factory(
        scopes=("a", "b", "c", "d"),
        query_kind="RELEVANT_TEXT",
        requested_mode="HYBRID",
        evidence_requirement="DISCOVERY_ONLY",
        anchor_kind=None,
        capabilities=("LEXICAL", "DENSE"),
    )
    planner = build_retrieval_planner()
    samples = []
    for _ in range(100):
        started = time.perf_counter_ns()
        decision = planner.plan(request)
        samples.append((time.perf_counter_ns() - started) / 1_000_000)
    assert len(decision.plan.steps) == 8
    p50 = statistics.median(samples)
    p95 = sorted(samples)[94]
    print(f"planner_candidate_ms p50={p50:.3f} p95={p95:.3f}; runtime latency not claimed")
    assert p95 < 20
