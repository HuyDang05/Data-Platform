"""F007 publication outbox → fake broker → Layer 2 intake (public event boundary)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from data_platform.foundation.infrastructure.queue.published_asset_sink import (
    LAYER2_INTAKE_TASK,
    CeleryPublishedAssetSink,
)
from data_platform.layer1.application.use_cases.dispatch_publication_outbox import (
    DispatchPublicationOutbox,
)
from data_platform.layer1.application.use_cases.enqueue_publication import EnqueuePublication
from data_platform.layer1.application.use_cases.execute_publication import ExecutePublication
from data_platform.layer1.application.use_cases.get_processing_plan import GetProcessingPlan
from data_platform.layer1.contracts.v7.processing_plan import processing_plan_view
from data_platform.layer1.infrastructure.catalog.fake import FakeCatalog
from data_platform.layer1.infrastructure.publication.file_policy import (
    FileCatalogMapping,
    FilePublicationPolicy,
)
from data_platform.layer1.workers.catalog_publish_task import CatalogPublishTaskHandler
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.infrastructure.intake.file_policy import FileIntakePolicy
from data_platform.layer2.infrastructure.layer1.plan_reader import ViewBackedProcessingPlanReader
from data_platform.layer2.workers.intake_task import IntakePublishedAssetHandler
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import NOW
from integration.layer1.test_f007_publish_sql import (
    CORRELATION,
    _AllowPublishers,
    _context,
    _MemoryPublisher,
    _PubUnit,
    _Repo,
    _tbl24,
)
from integration.layer2.memory_store import MemoryIntakeStore


class RecordingCelery:
    def __init__(self) -> None:
        self.sent: list[tuple[str, list[object], dict[str, Any]]] = []

    def send_task(self, name: str, args: list[object] | None = None, **kwargs: Any) -> None:
        self.sent.append((name, list(args or []), kwargs))


def publish_fixture_a() -> tuple[_Repo, _PubUnit, object]:
    asset_id = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
    asset, version = _tbl24(asset_id)
    unit = _PubUnit(
        {asset_id: asset},
        {(asset_id, 1): version},
        verified=[{"status": "VERIFIED", "effective": True}],
    )
    repo = _Repo(unit)
    mapping = FileCatalogMapping()
    policy = FilePublicationPolicy().load()
    catalog = FakeCatalog()
    clock = FixedClock(NOW)
    dispatcher = _MemoryPublisher()
    EnqueuePublication(
        repo, mapping, policy, _AllowPublishers(), dispatcher, clock
    ).execute(
        asset_id,
        asset_version=1,
        expected_catalog_version=1,
        idempotency_key="f008-handoff-a-0001",
        context=_context(),
    )
    celery = RecordingCelery()
    CatalogPublishTaskHandler(
        ExecutePublication(repo, catalog, mapping, policy, clock),
        DispatchPublicationOutbox(repo, CeleryPublishedAssetSink(celery)),  # type: ignore[arg-type]
    ).execute(dispatcher.messages[0])
    return repo, unit, celery


def consume_published_intake(repo: _Repo, celery: RecordingCelery) -> MemoryIntakeStore:
    store = MemoryIntakeStore()
    getter = GetProcessingPlan(repo)

    def fetch(tenant_id: str, plan_id: UUID, version: int) -> object:
        return processing_plan_view(
            getter.execute(
                plan_id,
                AccessContext(
                    environment_id="f001-test",
                    tenant_id=tenant_id,
                    actor_id="layer2-intake",
                    correlation_id=CORRELATION,
                ),
                version=version,
            )
        )

    handler = IntakePublishedAssetHandler(
        IngestPublishedAsset(
            store,
            ViewBackedProcessingPlanReader(fetch),  # type: ignore[arg-type]
            FileIntakePolicy().load(),
            FixedClock(NOW),
        )
    )
    for name, args, _kwargs in celery.sent:
        if name != LAYER2_INTAKE_TASK:
            continue
        handler.execute(args[0])  # type: ignore[arg-type]
    return store
