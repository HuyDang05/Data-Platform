"""F009-AC-022: secret canary never appears on task, store, metadata, or API."""

from __future__ import annotations

from json import dumps
from uuid import uuid4

import pytest

from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import MemoryIntakeStore
from integration.layer2.status_http import status_client, status_headers
from unit.layer2.conftest_f008 import NOW, TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store
from unit.layer2.test_f009_outbox_dispatch import RecordingPublisher

CANARY = f"f009-runtime-canary-{uuid4().hex}"


def _operational_surfaces(store: MemoryIntakeStore) -> str:
    return dumps(
        {
            "inbox": list(store.inbox.values()),
            "runs": list(store.runs.values()),
            "snapshots": list(store.snapshots.values()),
            "steps": store.steps,
            "outbox": store.outbox,
            "access_attempts": store.access_attempts,
            "extracted_batches": store.extracted_batches,
            "checkpoints": list(store.checkpoints.values()),
            "attempts": store.attempts,
            "artifacts": store.artifacts,
            "quality_reports": store.quality_reports,
            "outbox_events": store.outbox_events,
        },
        default=str,
    )


@pytest.mark.security
def test_secret_canary_absent_from_task_store_metadata_and_api() -> None:
    store = queued_intake_store()
    access = gold_access()
    access.password = CANARY  # type: ignore[attr-defined]
    run_id = next(iter(store.runs))
    publisher = RecordingPublisher()
    DispatchLayer2Outbox(store, publisher, FixedClock(NOW)).execute(TENANT, run_id)
    task = publisher.sent[0].model_dump(mode="json")
    process_structured(store, access).execute(TENANT, run_id)
    client = status_client(store)
    status = client.get(f"/api/v1/layer2/runs/{run_id}", headers=status_headers())
    quality = client.get(
        f"/api/v1/layer2/runs/{run_id}/quality-report",
        headers=status_headers(),
    )
    combined = "\n".join(
        (
            dumps(task, default=str),
            _operational_surfaces(store),
            status.text,
            quality.text,
            repr(access.sql_log),
        )
    )
    assert status.status_code == 200
    assert quality.status_code == 200
    assert CANARY not in combined
    assert "password" not in task
    assert "sql" not in task
