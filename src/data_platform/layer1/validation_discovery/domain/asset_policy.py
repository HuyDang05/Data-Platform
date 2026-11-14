"""Provider-aware Layer 1 asset eligibility policy v1.

Eligibility means catalog metadata and required identity binding are ready for a Layer 2 handoff.
It never means business fields or provider content were read or validated.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ELIGIBILITY_POLICY_VERSION = "asset-eligibility-v1"


@dataclass(frozen=True, slots=True)
class EligibilityResult:
    state: str
    reason: str
    publishable_asset: bool


_ELIGIBLE_MIME = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)
_OUT_OF_SCOPE_MIME = frozenset(
    {
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/sql",
        "application/x-sql",
        "application/x-database",
        "application/x-sqlite3",
        "application/vnd.sqlite3",
    }
)
_FOLDER_MIME = "application/vnd.google-apps.folder"
_SHORTCUT_MIME = "application/vnd.google-apps.shortcut"


def evaluate_asset(connector_key: str, kind: str, metadata: dict[str, Any]) -> EligibilityResult:
    """Return an explicit, reason-coded decision without filename inference."""
    if connector_key == "google-drive":
        return _evaluate_google_drive(kind, metadata)
    if connector_key == "mongodb":
        if kind == "COLLECTION":
            return EligibilityResult("ELIGIBLE", "MONGODB_COLLECTION_HANDOFF_READY", True)
        return EligibilityResult("OUT_OF_SCOPE", "MONGODB_TECHNICAL_NODE_NOT_PUBLISHABLE", False)
    return EligibilityResult("NEEDS_REVIEW", "CONNECTOR_POLICY_NOT_DEFINED", False)


def _evaluate_google_drive(kind: str, metadata: dict[str, Any]) -> EligibilityResult:
    mime_value = metadata.get("mime_type")
    mime = mime_value.strip().lower() if isinstance(mime_value, str) else ""
    if kind == "FOLDER" or mime == _FOLDER_MIME:
        return EligibilityResult("OUT_OF_SCOPE", "CONTAINER_NODE_NOT_PUBLISHABLE", False)
    if mime == _SHORTCUT_MIME:
        return EligibilityResult("NEEDS_REVIEW", "SHORTCUT_REQUIRES_REVIEW", False)
    if not mime:
        return EligibilityResult("NEEDS_REVIEW", "MIME_METADATA_MISSING", False)
    if mime in _ELIGIBLE_MIME:
        return EligibilityResult("ELIGIBLE", "MIME_ALLOWED_FOR_LAYER2_HANDOFF", True)
    if mime.startswith("application/vnd.google-apps."):
        return EligibilityResult("OUT_OF_SCOPE", "GOOGLE_NATIVE_DOCUMENT_UNSUPPORTED_V1", False)
    if mime.startswith("image/"):
        return EligibilityResult("OUT_OF_SCOPE", "IMAGE_REQUIRES_LAYER2_OCR_CONTRACT", False)
    if mime in _OUT_OF_SCOPE_MIME:
        return EligibilityResult("OUT_OF_SCOPE", "STRUCTURED_OR_DUMP_DATA_OUT_OF_SCOPE", False)
    return EligibilityResult("NEEDS_REVIEW", "MIME_TYPE_UNRECOGNIZED", False)


__all__ = ["ELIGIBILITY_POLICY_VERSION", "EligibilityResult", "evaluate_asset"]
