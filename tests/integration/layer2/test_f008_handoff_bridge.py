"""Dispatcher delivers public published events to intake through a fake broker."""

from __future__ import annotations

import pytest

from data_platform.foundation.infrastructure.queue.celery_app import LAYER2_INTAKE_QUEUE
from data_platform.foundation.infrastructure.queue.published_asset_sink import LAYER2_INTAKE_TASK
from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import OutboxState, PublicationStatus
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from integration.layer1.test_f007_publish_sql import _context
from integration.layer2.handoff_support import consume_published_intake, publish_fixture_a


@pytest.mark.integration
def test_dispatcher_fake_broker_ingests_one_queued_run() -> None:
    repo, unit, celery = publish_fixture_a()
    publication = GetPublication(repo).execute(
        next(iter(unit.publications.values())).id, _context()
    )
    assert publication.status is PublicationStatus.SUCCEEDED
    assert [item["event_type"] for item in unit.outbox] == [
        "catalog.publication_succeeded",
        "layer1.asset.published",
    ]
    assert {item["state"] for item in unit.outbox} == {OutboxState.SENT.value}
    assert len(celery.sent) == 1
    name, args, kwargs = celery.sent[0]
    assert name == LAYER2_INTAKE_TASK
    assert kwargs["queue"] == LAYER2_INTAKE_QUEUE
    envelope = args[0]
    assert envelope["operation"] == "intake_published_asset"
    assert envelope["event"]["event_type"] == "layer1.asset.published"

    store = consume_published_intake(repo, celery)
    assert len(store.runs) == 1
    run = next(iter(store.runs.values()))
    assert run["status"] == ProcessingRunStatus.QUEUED.value
    assert str(run["correlation_id"]) == str(publication.correlation_id)
    assert store.source_adapter_calls == 0
