"""M06 snapshot authority mapping."""

from typing import Any


def map_snapshot_states(result: Any) -> dict[str, str]:
    state = getattr(result, "status", "UNVERIFIABLE")
    mapped = {
        "STILL_ELIGIBLE": "STILL_ELIGIBLE",
        "RETRY_WHOLE_REQUEST": "CHANGED",
        "REVOKED": "REVOKED",
    }.get(str(state), "UNVERIFIABLE")
    manifest_id = getattr(result, "manifest_id", None) or getattr(result, "binding_ref", "unknown")
    return {str(manifest_id): mapped}
