"""Safe audit projection helpers."""

from typing import Any

ALLOWED_AUDIT_FIELDS = frozenset(
    {
        "request_id",
        "attempt_id",
        "correlation_id",
        "principal_id",
        "organization_id",
        "policy_id",
        "policy_revision",
        "policy_checksum",
        "decision",
        "outcome",
        "producer_ids",
        "allowed_hit_count",
        "denied_hit_count",
        "mask_count",
        "drop_count",
        "reason_codes",
        "timing_bucket",
        "evidence_classification",
    }
)


def allowlist_audit(values: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in values.items() if key in ALLOWED_AUDIT_FIELDS}


def timing_bucket(milliseconds: float) -> str:
    for limit, name in ((10, "LT_10MS"), (50, "LT_50MS"), (100, "LT_100MS"), (500, "LT_500MS")):
        if milliseconds < limit:
            return name
    return "GTE_500MS"
