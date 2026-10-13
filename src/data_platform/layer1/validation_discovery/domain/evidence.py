"""Safe evidence normalization and bounded serialization."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from .errors import ProhibitedContent

MAX_EVIDENCE_BYTES = 32 * 1024
ALLOWED_KEYS = frozenset(
    {
        "attempt",
        "category",
        "code",
        "duration_ms",
        "endpoint_kind",
        "provider_code",
        "retry_after_seconds",
        "status",
        "tls_version",
        "warning_codes",
    }
)
PROHIBITED_FRAGMENTS = ("password", "secret", "token", "authorization", "cookie", "private_key")


@dataclass(frozen=True, slots=True)
class SafeEvidence:
    values: dict[str, Any]
    serialized: bytes
    original_size: int
    truncated: bool
    native_error_fingerprint: str | None


def fingerprint_native_error(error: BaseException) -> str:
    stable = f"{type(error).__module__}.{type(error).__qualname__}:{error}"
    return hashlib.sha256(stable.encode()).hexdigest()


def sanitize_evidence(
    evidence: dict[str, Any], *, native_error: BaseException | None = None
) -> SafeEvidence:
    for key in evidence:
        lowered = key.lower()
        if any(fragment in lowered for fragment in PROHIBITED_FRAGMENTS):
            raise ProhibitedContent(f"prohibited evidence key: {key}")
    safe = {key: evidence[key] for key in sorted(evidence) if key in ALLOWED_KEYS}
    raw = json.dumps(safe, sort_keys=True, separators=(",", ":"), default=str).encode()
    original_size = len(raw)
    truncated = original_size > MAX_EVIDENCE_BYTES
    if truncated:
        safe = {
            "code": safe.get("code", "EVIDENCE_TRUNCATED"),
            "status": safe.get("status", "FAILED"),
        }
        raw = json.dumps(safe, sort_keys=True, separators=(",", ":")).encode()
    return SafeEvidence(
        values=safe,
        serialized=raw,
        original_size=original_size,
        truncated=truncated,
        native_error_fingerprint=(
            fingerprint_native_error(native_error) if native_error is not None else None
        ),
    )
