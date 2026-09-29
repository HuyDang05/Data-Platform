"""Same extracted payload and ruleset produce the same normalized checksum."""

from __future__ import annotations

from json import loads

import pytest

from data_platform.layer2.domain.normalization import normalize_customer_record
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from integration.layer2.memory_store import MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store
from unit.layer2.gold_customers_f009 import gold_customer_rows


def _normalized_bytes(store: MemoryIntakeStore) -> bytes:
    artifact = next(row for row in store.artifacts if row["kind"] == "NORMALIZED_DATASET")
    return store.staging.read(artifact_id=artifact["artifact_id"])


@pytest.mark.integration
def test_normalize_replay_keeps_content_checksum() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    process_structured(store, access).execute(TENANT, run_id)
    first = _normalized_bytes(store)
    records = [loads(line) for line in first.decode("utf-8").splitlines() if line]
    assert len(records) == 10
    gold = {int(row["id"]): row for row in gold_customer_rows()}
    run = store.runs[run_id]
    step = next(item for item in store.steps if item["run_id"] == run_id)
    profile = load_extraction_profile()
    replayed = [
        normalize_customer_record(
            gold[int(record["source_record_id"])],
            tenant_id=TENANT,
            run_id=run_id,
            step_id=step["step_id"],
            batch_sequence=int(record["batch_sequence"]),
            source_id=run["source_id"],
            asset_id=run["asset_id"],
            asset_version=int(run["asset_version"]),
            profile=profile,
            observed_at=NOW,
        )
        for record in records
    ]
    assert [item["record_checksum"] for item in replayed] == [
        item["record_checksum"] for item in records
    ]
    process_structured(store, access).execute(TENANT, run_id)
    assert _normalized_bytes(store) == first
    assert len([row for row in store.artifacts if row["kind"] == "NORMALIZED_DATASET"]) == 1
