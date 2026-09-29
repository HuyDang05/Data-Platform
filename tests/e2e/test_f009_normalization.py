"""E2E F009-AC-013-015: deterministic normalize, name NFC, optional value states."""

from __future__ import annotations

import unicodedata
from json import loads

import pytest

from data_platform.layer2.domain.normalization import normalize_customer_record, normalize_name
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from integration.layer2.memory_store import MemoryIntakeStore
from unit.layer2.conftest_f008 import NOW, TENANT
from unit.layer2.f009_extract_support import gold_access, process_structured, queued_intake_store
from unit.layer2.gold_customers_f009 import gold_customer_rows


def _records(store: MemoryIntakeStore) -> list[dict[str, object]]:
    artifact = next(row for row in store.artifacts if row["kind"] == "NORMALIZED_DATASET")
    payload = store.staging.read(artifact_id=artifact["artifact_id"])
    return [loads(line) for line in payload.decode("utf-8").splitlines() if line]


@pytest.mark.e2e
def test_ac013_normalize_twice_same_checksum() -> None:
    store = queued_intake_store()
    access = gold_access()
    run_id = next(iter(store.runs))
    process_structured(store, access).execute(TENANT, run_id)
    records = _records(store)
    gold = {int(row["id"]): row for row in gold_customer_rows()}
    run = store.runs[run_id]
    step = next(item for item in store.steps if item["run_id"] == run_id)
    profile = load_extraction_profile()
    first = [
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
    second = [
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
    assert [item["record_checksum"] for item in first] == [
        item["record_checksum"] for item in second
    ]
    assert [item["record_checksum"] for item in first] == [
        item["record_checksum"] for item in records
    ]


@pytest.mark.e2e
def test_ac014_name_nfc_and_whitespace() -> None:
    nfd = "Caf\u0065\u0301 Dupont"
    nfc = unicodedata.normalize("NFC", nfd)
    assert "\u0301" not in nfc
    assert normalize_name(nfd)["value"] == nfc
    store = queued_intake_store()
    process_structured(store, gold_access()).execute(TENANT, next(iter(store.runs)))
    by_id = {int(row["source_record_id"]): row for row in _records(store)}
    assert by_id[2]["name"]["value"] == "Nguyễn Văn A"
    assert "\u0301" not in str(by_id[3]["name"]["value"])
    assert by_id[2]["name"]["value"] != "NGUYỄN VĂN A"


@pytest.mark.e2e
def test_ac015_optional_email_phone_birth_states() -> None:
    store = queued_intake_store()
    process_structured(store, gold_access()).execute(TENANT, next(iter(store.runs)))
    by_id = {int(row["source_record_id"]): row for row in _records(store)}
    assert by_id[5]["email"]["state"] == "SOURCE_NULL"
    assert by_id[8]["email"]["state"] == "INVALID"
    assert by_id[6]["phone"]["value"] == "+84901234567"
    assert by_id[7]["phone"]["state"] == "INVALID"
    assert not str(by_id[7]["phone"].get("value") or "").startswith("+84")
    assert by_id[3]["birth_date"]["state"] == "SOURCE_MISSING"
    assert by_id[10]["birth_date"]["state"] == "INVALID"
    assert by_id[1]["email"]["state"] == "PRESENT"
