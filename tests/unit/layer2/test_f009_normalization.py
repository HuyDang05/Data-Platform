"""Customer-normalize-f009-v1 field rules."""

from __future__ import annotations

import unicodedata

import pytest

from data_platform.layer2.domain.normalization import (
    RULESET_VERSION,
    normalize_customer_record,
    normalize_email,
    normalize_name,
    normalize_phone,
)
from data_platform.layer2.infrastructure.intake.extraction_profile import load_extraction_profile
from unit.layer2.conftest_f008 import ASSET_ID, NOW, SOURCE_ID, TENANT
from unit.layer2.gold_customers_f009 import gold_customer_rows
from uuid import UUID

STEP_ID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
RUN_ID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")


def _record(row: dict) -> dict:
    return normalize_customer_record(
        row,
        tenant_id=TENANT,
        run_id=RUN_ID,
        step_id=STEP_ID,
        batch_sequence=1,
        source_id=SOURCE_ID,
        asset_id=ASSET_ID,
        asset_version=1,
        profile=load_extraction_profile(),
        observed_at=NOW,
    )


@pytest.mark.unit
def test_name_nfc_trim_collapse_without_title_case() -> None:
    nfd = "Caf\u0065\u0301 Dupont"
    nfc = unicodedata.normalize("NFC", nfd)
    assert "\u0301" in nfd
    assert "\u0301" not in nfc
    assert normalize_name(nfd) == {"state": "PRESENT", "value": nfc}
    assert normalize_name("  Nguyễn  Văn   A  ") == {"state": "PRESENT", "value": "Nguyễn Văn A"}
    assert normalize_name("nguyễn văn") == {"state": "PRESENT", "value": "nguyễn văn"}
    assert normalize_name("   ") == {"state": "INVALID", "value": None}


@pytest.mark.unit
def test_email_null_missing_and_invalid() -> None:
    assert normalize_email(None, present=True)["state"] == "SOURCE_NULL"
    assert normalize_email(None, present=False)["state"] == "SOURCE_MISSING"
    assert normalize_email("  User@EXAMPLE.COM  ", present=True) == {
        "state": "PRESENT",
        "value": "User@example.com",
    }
    assert normalize_email("not-an-email", present=True)["state"] == "INVALID"


@pytest.mark.unit
def test_phone_e164_only_with_profile_region() -> None:
    assert normalize_phone("+84901234567", present=True, region="VN") == {
        "state": "PRESENT",
        "value": "+84901234567",
    }
    assert normalize_phone("090-123-4567", present=True, region="VN") == {
        "state": "PRESENT",
        "value": "+84901234567",
    }
    unknown = normalize_phone("00-11-22", present=True, region="VN")
    assert unknown["state"] == "INVALID"
    assert unknown["value"] in {None, "001122", "+1122"}
    assert unknown.get("value") != "+84001122"
    no_region = normalize_phone("090-123-4567", present=True, region=None)
    assert no_region["value"] != "+84901234567"


@pytest.mark.unit
def test_id_and_created_at_and_birth_states() -> None:
    rows = {int(row["id"]): row for row in gold_customer_rows()}
    clean = _record(rows[1])
    assert clean["customer_id"] == {"state": "PRESENT", "value": "1"}
    assert clean["created_at"]["state"] == "PRESENT"
    assert rows[5]["email"] is None
    null_email = _record(rows[5])
    assert null_email["email"]["state"] == "SOURCE_NULL"
    invalid_birth = _record(rows[10])
    assert invalid_birth["birth_date"]["state"] == "INVALID"
    missing_birth = _record(rows[3])
    assert missing_birth["birth_date"]["state"] == "SOURCE_MISSING"
    assert clean["record_checksum"] == _record(rows[1])["record_checksum"]
    assert all(item["raw_value_ref"] is None for item in clean["field_provenance"])
    assert clean["ruleset_version"] == RULESET_VERSION
    assert "entity" not in clean
    assert "canonical" not in clean
