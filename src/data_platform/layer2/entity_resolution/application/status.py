import json
from collections.abc import Mapping


def project_status(
    state: str,
    references: Mapping[str, str],
    counts: Mapping[str, int],
    reason_code: str | None = None,
) -> bytes:
    payload: dict[str, object] = {
        "state": state,
        "references": dict(sorted(references.items())),
        "counts": dict(sorted(counts.items())),
    }
    if reason_code:
        payload["reason_code"] = reason_code
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
