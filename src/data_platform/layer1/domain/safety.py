"""Deterministic credential-like and secret-pattern detection for F005."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

_CREDENTIAL_TOKENS = (
    "token",
    "secret",
    "password",
    "passwd",
    "api_key",
    "apikey",
    "credential",
    "private_key",
)
_SYNTHETIC_MARKERS = ("api_key", "f005_synthetic", "beginswithsk", "aws_secret")


@dataclass(frozen=True, slots=True)
class FieldObservation:
    name: str
    source_datatype: str = "text"
    comment: str | None = None
    sample_pattern: str | None = None


@dataclass(frozen=True, slots=True)
class SafetyHit:
    detector: str
    reason_code: str
    field_path: str
    decision: str = "BLOCKED"


def _normalized(value: str) -> str:
    return "".join(character.lower() if character.isalnum() else "_" for character in value)


def detect_credential_like(fields: Sequence[FieldObservation]) -> tuple[SafetyHit, ...]:
    """Return fail-closed hits for credential-like names or synthetic samples."""
    hits: list[SafetyHit] = []
    for field in fields:
        blob = _normalized(
            " ".join(
                part
                for part in (field.name, field.comment or "", field.sample_pattern or "")
                if part
            )
        )
        compact = blob.replace("_", "")
        if any(token in blob or token.replace("_", "") in compact for token in _CREDENTIAL_TOKENS):
            hits.append(
                SafetyHit(
                    detector="rules-f005-v1.safety.credential_like",
                    reason_code="CREDENTIAL_LIKE_FIELD",
                    field_path=field.name,
                )
            )
            continue
        sample = (field.sample_pattern or "").lower()
        if any(marker in sample for marker in _SYNTHETIC_MARKERS):
            hits.append(
                SafetyHit(
                    detector="rules-f005-v1.safety.credential_like",
                    reason_code="CREDENTIAL_LIKE_SAMPLE",
                    field_path=field.name,
                )
            )
    return tuple(hits)
