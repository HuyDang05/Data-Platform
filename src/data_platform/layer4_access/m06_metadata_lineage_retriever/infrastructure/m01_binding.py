"""Map M01 authority intents into exact domain values."""

from typing import Any

from ..domain.bindings import CurrentIntent, PinnedIntent, VerifiedSnapshotBinding


def to_snapshot_intent(
    organization_id: str, value: Any
) -> CurrentIntent | PinnedIntent | VerifiedSnapshotBinding:
    if value.mode == "CURRENT":
        return CurrentIntent(organization_id, value.scope_key, value.expected_head_token)
    if value.mode == "PINNED_MANIFEST":
        return PinnedIntent(
            organization_id,
            value.scope_key,
            value.manifest_id,
            value.manifest_version,
            value.manifest_checksum,
            value.historical_access_reason,
            value.permission_ref,
        )
    binding = value.binding
    return VerifiedSnapshotBinding(**binding.model_dump())


__all__ = ["to_snapshot_intent"]
