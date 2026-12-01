"""Shared deterministic fixtures for L4-M08 tests."""

from datetime import UTC, datetime, timedelta

from data_platform.layer4_access.m08_access_policy.public.v1 import (
    AuthorizedQueryContextV1,
    ObligationV1,
    PolicySnapshotV1,
    TypedGrantSetV1,
)

CHECKSUM = "sha256:" + "1" * 64
NOW = datetime(2026, 11, 22, tzinfo=UTC)


def grants(**changes: object) -> TypedGrantSetV1:
    values = {
        "scopes": ("orders",),
        "modes": ("CURRENT",),
        "asset_ids": ("asset-orders",),
        "source_ids": ("crm",),
        "classifications": ("INTERNAL",),
        "field_ids": ("order_id", "phone"),
        "row_rule_refs": (),
        "historical_access": False,
    }
    values.update(changes)
    return TypedGrantSetV1.model_validate(values)


def snapshot(**changes: object) -> PolicySnapshotV1:
    values = {
        "policy_id": "policy-support",
        "revision": 1,
        "checksum": CHECKSUM,
        "organization_id": "org-a",
        "effective_from": NOW - timedelta(days=1),
        "effective_until": NOW + timedelta(days=1),
        "active": True,
        "revoked_at": None,
        "source_kind": "POC_FIXTURE",
        "owner_contract_version": "1.0",
        "purposes": ("support",),
        "grants": grants(),
        "obligations": (
            ObligationV1(obligation_id="mask-phone", kind="MASK", method_ref="last4-v1"),
        ),
    }
    values.update(changes)
    return PolicySnapshotV1.model_validate(values)


def context(**changes: object) -> AuthorizedQueryContextV1:
    values = {
        "request_id": "req-1",
        "attempt_id": "attempt-1",
        "attempt_number": 0,
        "principal_id": "principal-1",
        "organization_id": "org-a",
        "purpose": "support",
        "policy_id": "policy-support",
        "policy_revision": 1,
        "policy_checksum": CHECKSUM,
        "decision": "ALLOW_WITH_MASKING",
        "scopes": ("orders",),
        "modes": ("CURRENT",),
        "asset_ids": ("asset-orders",),
        "source_ids": ("crm",),
        "classifications": ("INTERNAL",),
        "field_ids": ("order_id", "phone"),
        "row_rule_refs": (),
        "historical_access": False,
        "snapshot_mode": "CURRENT",
        "manifest_ids": ("manifest-1",),
        "obligation_ids": ("mask-phone",),
        "issued_at": NOW,
        "deadline_at": NOW + timedelta(minutes=1),
        "context_fingerprint": CHECKSUM,
    }
    values.update(changes)
    return AuthorizedQueryContextV1.model_validate(values)


class FixedClock:
    def now(self) -> datetime:
        return NOW
