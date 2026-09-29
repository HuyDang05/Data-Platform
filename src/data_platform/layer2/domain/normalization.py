"""Deterministic customer-normalize-f009-v1. One source record in, one record out."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from data_platform.layer2.domain.extraction_profile import ExtractionProfile
from data_platform.layer2.domain.provenance import field_provenance, stable_record_checksum

RULESET_ID = "customer-normalize-f009-v1"
RULESET_VERSION = "customer-normalize-f009-v1"
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_ISO_DATE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def valued(state: str, value: str | None = None) -> dict[str, str | None]:
    return {"state": state, "value": value}


def _nfc_collapse(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).split())


def normalize_customer_id(raw: object) -> dict[str, str | None]:
    if raw is None:
        return valued("SOURCE_NULL")
    try:
        number = int(str(raw).strip())
    except ValueError:
        return valued("INVALID")
    if number <= 0:
        return valued("INVALID")
    return valued("PRESENT", str(number))


def normalize_name(raw: object) -> dict[str, str | None]:
    if raw is None:
        return valued("SOURCE_NULL")
    collapsed = _nfc_collapse(str(raw))
    if not collapsed:
        return valued("INVALID")
    return valued("PRESENT", collapsed)


def normalize_email(raw: object, *, present: bool) -> dict[str, str | None]:
    if not present:
        return valued("SOURCE_MISSING")
    if raw is None:
        return valued("SOURCE_NULL")
    trimmed = unicodedata.normalize("NFC", str(raw)).strip()
    if not trimmed:
        return valued("INVALID")
    if not _EMAIL.fullmatch(trimmed):
        return valued("INVALID")
    local, _, domain = trimmed.partition("@")
    return valued("PRESENT", f"{local}@{domain.lower()}")


def _digits_and_plus(text: str) -> str:
    stripped = re.sub(r"[^\d+]", "", text.strip())
    if stripped.startswith("00"):
        stripped = "+" + stripped[2:]
    return stripped


def normalize_phone(raw: object, *, present: bool, region: str | None) -> dict[str, str | None]:
    if not present:
        return valued("SOURCE_MISSING")
    if raw is None:
        return valued("SOURCE_NULL")
    compact = _digits_and_plus(unicodedata.normalize("NFC", str(raw)))
    if not compact:
        return valued("INVALID")
    if compact.startswith("+") and compact[1:].isdigit() and len(compact) >= 8:
        return valued("PRESENT", compact)
    if region == "VN":
        digits = compact[1:] if compact.startswith("+") else compact
        if digits.startswith("84") and len(digits) >= 11:
            return valued("PRESENT", f"+{digits}")
        if digits.startswith("0") and len(digits) == 10 and digits[1:].isdigit():
            return valued("PRESENT", f"+84{digits[1:]}")
        return valued("INVALID", compact)
    return valued("PRESENT", compact)


def normalize_birth_date(raw: object, *, present: bool) -> dict[str, str | None]:
    if not present:
        return valued("SOURCE_MISSING")
    if raw is None:
        return valued("SOURCE_NULL")
    text = unicodedata.normalize("NFC", str(raw)).strip()
    match = _ISO_DATE.fullmatch(text)
    if match is None:
        return valued("INVALID")
    year, month, day = (int(part) for part in match.groups())
    try:
        datetime(year, month, day, tzinfo=UTC)
    except ValueError:
        return valued("INVALID")
    return valued("PRESENT", f"{year:04d}-{month:02d}-{day:02d}")


def normalize_created_at(raw: object) -> dict[str, str | None]:
    if raw is None:
        return valued("SOURCE_NULL")
    text = str(raw).strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return valued("INVALID")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return valued("INVALID")
    return valued("PRESENT", parsed.astimezone(UTC).isoformat())


def _profile_mapping(row: Mapping[str, Any]) -> Mapping[str, Any]:
    profile = row.get("profile")
    if not isinstance(profile, Mapping):
        return {}
    return profile


def normalize_customer_record(
    row: Mapping[str, Any],
    *,
    tenant_id: str,
    run_id: UUID,
    step_id: UUID,
    batch_sequence: int,
    source_id: UUID,
    asset_id: UUID,
    asset_version: int,
    profile: ExtractionProfile,
    observed_at: datetime,
) -> dict[str, Any]:
    nested = _profile_mapping(row)
    phone_present = "phone" in nested
    birth_present = "birth_date" in nested
    email_present = "email" in row
    customer_id = normalize_customer_id(row.get("id"))
    name = normalize_name(row.get("name") if "name" in row else None)
    if "name" not in row:
        name = valued("SOURCE_MISSING")
    email = normalize_email(row.get("email"), present=email_present)
    phone = normalize_phone(
        nested.get("phone"),
        present=phone_present,
        region=profile.default_region,
    )
    birth_date = normalize_birth_date(nested.get("birth_date"), present=birth_present)
    created_at = normalize_created_at(row.get("created_at") if "created_at" in row else None)
    if "created_at" not in row:
        created_at = valued("SOURCE_MISSING")
    optional_invalid = any(
        field["state"] == "INVALID" for field in (email, phone, birth_date)
    )
    disposition = "ACCEPTED_WITH_WARNINGS" if optional_invalid else "ACCEPTED"
    source_record_id = str(customer_id["value"] or row.get("id") or "")
    ruleset = profile.normalization_ruleset_version
    provenance = [
        field_provenance(
            field="customer_id",
            source_path="id",
            raw=row.get("id"),
            rule_id="customer-id",
            rule_version=ruleset,
            transformed_at=observed_at,
            validation_outcome=str(customer_id["state"]),
        ),
        field_provenance(
            field="name",
            source_path="name",
            raw=row.get("name"),
            rule_id="customer-name",
            rule_version=ruleset,
            transformed_at=observed_at,
            validation_outcome=str(name["state"]),
        ),
        field_provenance(
            field="email",
            source_path="email",
            raw=row.get("email") if email_present else None,
            rule_id="customer-email",
            rule_version=ruleset,
            transformed_at=observed_at,
            validation_outcome=str(email["state"]),
        ),
        field_provenance(
            field="phone",
            source_path="profile.phone",
            raw=nested.get("phone") if phone_present else None,
            rule_id="customer-phone",
            rule_version=ruleset,
            transformed_at=observed_at,
            validation_outcome=str(phone["state"]),
        ),
        field_provenance(
            field="birth_date",
            source_path="profile.birth_date",
            raw=nested.get("birth_date") if birth_present else None,
            rule_id="customer-birth-date",
            rule_version=ruleset,
            transformed_at=observed_at,
            validation_outcome=str(birth_date["state"]),
        ),
        field_provenance(
            field="created_at",
            source_path="created_at",
            raw=row.get("created_at"),
            rule_id="customer-created-at",
            rule_version=ruleset,
            transformed_at=observed_at,
            validation_outcome=str(created_at["state"]),
        ),
    ]
    checksum = stable_record_checksum(
        {
            "source_record_id": source_record_id,
            "customer_id": customer_id,
            "name": name,
            "email": email,
            "phone": phone,
            "birth_date": birth_date,
            "created_at": created_at,
            "ruleset_version": ruleset,
        }
    )
    return {
        "schema_version": "1.0",
        "tenant_id": tenant_id,
        "run_id": str(run_id),
        "step_id": str(step_id),
        "batch_sequence": batch_sequence,
        "source_id": str(source_id),
        "asset_id": str(asset_id),
        "asset_version": asset_version,
        "source_record_id": source_record_id,
        "source_locator": f"{profile.schema_name}.{profile.object_name}#id={source_record_id}",
        "customer_id": customer_id,
        "name": name,
        "email": email,
        "phone": phone,
        "birth_date": birth_date,
        "created_at": created_at,
        "ruleset_id": profile.normalization_ruleset_id,
        "ruleset_version": ruleset,
        "record_checksum": checksum,
        "observed_at": observed_at.isoformat(),
        "quality_disposition": disposition,
        "field_provenance": provenance,
    }


def records_to_ndjson(records: list[dict[str, Any]]) -> bytes:
    from json import dumps

    lines = [
        dumps(record, sort_keys=True, default=str, separators=(",", ":")) for record in records
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")
