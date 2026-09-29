"""E2E F009-AC-010 / AC-018 / AC-024: F007 publication → F008 QUEUED → F009 ready."""

from __future__ import annotations

from hashlib import sha256
from json import loads
from uuid import UUID

import pytest

from data_platform.layer1.application.use_cases.get_publication import GetPublication
from data_platform.layer1.domain.publication_states import PublicationStatus
from data_platform.layer2.application.structured_metrics import StructuredProcessingMetrics
from data_platform.layer2.application.use_cases.dispatch_layer2_outbox import DispatchLayer2Outbox
from data_platform.layer2.domain.extraction_profile import ExtractionProfile
from data_platform.layer2.domain.run_states import ProcessingRunStatus
from data_platform.layer2.domain.source_binding import SourceBinding
from data_platform.layer2.infrastructure.intake.extraction_profile import (
    FileExtractionProfileCatalog,
)
from data_platform.layer2.infrastructure.postgres.bindings import FileSourceBindingCatalog
from data_platform.layer2.workers.structured_processing_task import StructuredProcessingHandler
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f007_publish_sql import _context
from integration.layer2.handoff_support import consume_published_intake, publish_fixture_a
from unit.layer2.conftest_f008 import NOW
from unit.layer2.f009_extract_support import gold_access, process_structured
from unit.layer2.test_f009_outbox_dispatch import RecordingPublisher


class _GoldProfiles:
    def load_for(self, *, tenant_id: str, object_name: str) -> ExtractionProfile | None:
        del tenant_id
        return FileExtractionProfileCatalog().load_for(
            tenant_id="local-demo", object_name=object_name
        )


class _GoldBindings:
    def find(self, *, tenant_id: str, source_id: UUID) -> SourceBinding | None:
        del tenant_id
        return FileSourceBindingCatalog().find(tenant_id="local-demo", source_id=source_id)


@pytest.mark.e2e
def test_ac010_ac018_ac024_f007_f008_f009_vertical_slice(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level("INFO", logger="data_platform.layer2.structured")
    repo, unit, celery = publish_fixture_a()
    publication = GetPublication(repo).execute(
        next(iter(unit.publications.values())).id, _context()
    )
    assert publication.status is PublicationStatus.SUCCEEDED
    store = consume_published_intake(repo, celery)
    assert len(store.runs) == 1
    run_id = next(iter(store.runs))
    run = store.runs[run_id]
    tenant_id = str(run["tenant_id"])
    assert str(run["correlation_id"]) == str(publication.correlation_id)
    assert run["status"] == ProcessingRunStatus.QUEUED.value

    publisher = RecordingPublisher()
    DispatchLayer2Outbox(store, publisher, FixedClock(NOW)).execute(tenant_id, run_id)
    access = gold_access()
    metrics = StructuredProcessingMetrics()
    handler = StructuredProcessingHandler(
        process_structured(
            store,
            access,
            profiles=_GoldProfiles(),
            bindings=_GoldBindings(),
            metrics=metrics,
        )
    )
    outcome = handler.execute(publisher.sent[0].model_dump(mode="json"))

    assert outcome["status"] == ProcessingRunStatus.READY_FOR_ENTITY_RESOLUTION.value
    assert store.runs[run_id]["status"] != "SUCCEEDED"
    kinds = [str(row["kind"]) for row in store.artifacts]
    assert kinds.count("NORMALIZED_DATASET") == 1
    assert kinds.count("QUALITY_REPORT") == 1
    assert kinds.count("STRUCTURED_MANIFEST") == 1
    markers = {str(row["source_snapshot_marker"]) for row in store.extracted_batches}
    assert markers == {access.snapshot_marker}
    manifest_row = next(row for row in store.artifacts if row["kind"] == "STRUCTURED_MANIFEST")
    manifest = loads(store.staging.read(artifact_id=manifest_row["artifact_id"]).decode("utf-8"))
    assert manifest["source_snapshot_marker"] == access.snapshot_marker
    assert manifest["correlation_id"] == str(publication.correlation_id)
    for row in store.artifacts:
        payload = store.staging.read(artifact_id=row["artifact_id"])
        assert sha256(payload).hexdigest() == row["checksum_sha256"]
        assert len(payload) == int(row["size_bytes"])
    assert store.outbox_events[0]["payload"]["correlation_id"] == str(publication.correlation_id)
    assert store.outbox_events[0]["payload"]["structured_manifest_ref"] == manifest_row["uri"]
    assert access.dml_calls == 0
    joined = " ".join(record.message for record in caplog.records)
    assert "layer2.structured.complete" in joined
    assert str(publication.correlation_id) in caplog.text
    assert "clean@example.com" not in caplog.text
    assert "SELECT" not in caplog.text
    assert metrics.batches_committed == 4
    assert metrics.quality_pass == 1
