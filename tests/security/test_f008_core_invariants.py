"""F008 core invariants: no extractors, correlation continuity, intake metrics."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.domain.run_states import InboxStatus, ProcessingRunStatus
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    CORRELATION,
    NOW,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)

_FORBIDDEN_IMPORTS = frozenset(
    {
        "polars",
        "langgraph",
        "langchain",
        "openai",
        "anthropic",
    }
)
_EXTRACTOR_TOKENS = (
    "sql extractor",
    "run_extractor",
    "execute_structured_extraction",
)


def _layer2_python_files() -> tuple[Path, ...]:
    return tuple(sorted(Path("src/data_platform/layer2").rglob("*.py")))


@pytest.mark.security
def test_layer2_intake_has_no_extractor_or_llm_runtime() -> None:
    for path in _layer2_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=path.as_posix())
        imported: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.append(node.module.split(".", 1)[0])
        assert _FORBIDDEN_IMPORTS.isdisjoint(imported), path
        lowered = path.read_text(encoding="utf-8").casefold()
        for token in _EXTRACTOR_TOKENS:
            assert token not in lowered, path


@pytest.mark.security
def test_valid_intake_keeps_correlation_and_does_not_touch_sources() -> None:
    store = MemoryIntakeStore()
    use_case = IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    )
    result = use_case.execute(valid_published_event())
    run = next(iter(store.runs.values()))
    snapshot = next(iter(store.snapshots.values()))
    inbox = next(iter(store.inbox.values()))
    outbox = store.outbox[0]
    assert result.correlation_id == CORRELATION
    assert inbox["correlation_id"] == CORRELATION
    assert run["correlation_id"] == CORRELATION
    assert snapshot["correlation_id"] == CORRELATION
    assert outbox["correlation_id"] == CORRELATION
    assert run["status"] == ProcessingRunStatus.QUEUED.value
    assert inbox["status"] == InboxStatus.ACCEPTED.value
    assert store.source_adapter_calls == 0
    assert "password" not in repr(run).casefold()
    counts = use_case.metrics.as_dict()
    assert counts["received"] == 1
    assert counts["accepted"] == 1
    assert counts["queued_runs"] == 1
    assert counts["deduplicated"] == 0
    assert set(counts) >= {
        "received",
        "accepted",
        "deduplicated",
        "blocked",
        "failed",
        "rejected",
        "retry_exhausted",
        "queued_runs",
    }


@pytest.mark.security
def test_redelivery_increments_deduplicated_metric_not_runs() -> None:
    store = MemoryIntakeStore()
    use_case = IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    )
    first = use_case.execute(valid_published_event())
    second = use_case.execute(valid_published_event())
    assert first.run_id == second.run_id
    assert len(store.runs) == 1
    assert store.source_adapter_calls == 0
    assert use_case.metrics.deduplicated == 1
    assert use_case.metrics.queued_runs == 1
