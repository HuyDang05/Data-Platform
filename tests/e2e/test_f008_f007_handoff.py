"""E2E AC-015: F007 gold SQL publication outbox → F008 QUEUED on the public event."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from integration.layer1.test_f007_publish_sql import _context
from integration.layer2.handoff_support import consume_published_intake, publish_fixture_a


@pytest.mark.e2e
def test_ac015_f007_gold_sql_handoff_queues_one_run() -> None:
    layer1_worker = Path("src/data_platform/layer1/workers/catalog_publish_task.py")
    tree = ast.parse(layer1_worker.read_text(encoding="utf-8"))
    imported = [
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module
    ]
    assert not any(
        module == "data_platform.layer2" or module.startswith("data_platform.layer2.")
        for module in imported
    )

    repo, unit, celery = publish_fixture_a()
    publication = GetPublication(repo).execute(
        next(iter(unit.publications.values())).id, _context()
    )
    assert publication.status is PublicationStatus.SUCCEEDED
    store = consume_published_intake(repo, celery)
    run = next(iter(store.runs.values()))
    snapshot = next(iter(store.snapshots.values()))
    assert run["status"] == ProcessingRunStatus.QUEUED.value
    assert len(store.runs) == 1
    assert str(run["correlation_id"]) == str(publication.correlation_id)
    assert str(snapshot["correlation_id"]) == str(publication.correlation_id)
    assert store.source_adapter_calls == 0
    published = next(
        item["payload"] for item in unit.outbox if item["event_type"] == "layer1.asset.published"
    )
    assert published["correlation_id"] == str(publication.correlation_id)
    assert published["event_id"] == str(run["origin_event_id"])
