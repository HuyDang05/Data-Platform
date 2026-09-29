"""Shared F009 extract-test helpers."""

from __future__ import annotations

from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.application.use_cases.process_structured_run import ProcessStructuredRun
from data_platform.layer2.infrastructure.postgres.controlled_access import MemoryControlledAccess
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, intake_policy, valid_plan_document, valid_published_event
from unit.layer2.gold_customers_f009 import gold_customer_rows


def queued_intake_store() -> MemoryIntakeStore:
    store = MemoryIntakeStore()
    IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    ).execute(valid_published_event())
    return store


def gold_access(
    *,
    schema_columns: dict[str, str] | None = None,
    snapshot_marker: str = "fake-snapshot-1",
) -> MemoryControlledAccess:
    return MemoryControlledAccess(
        gold_customer_rows(),
        schema_columns=schema_columns,
        snapshot_marker=snapshot_marker,
    )


def process_structured(
    store: MemoryIntakeStore,
    access: MemoryControlledAccess,
    **kwargs: object,
) -> ProcessStructuredRun:
    kwargs.setdefault("staging", store.staging)
    return ProcessStructuredRun(store, access, FixedClock(NOW), **kwargs)  # type: ignore[misc]
