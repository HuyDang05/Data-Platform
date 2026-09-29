"""Versioned StructuredExtractionProfile loaded from reviewed gold files."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from data_platform.layer2.domain.extraction_profile import ExtractionProfile

ROOT = Path(__file__).resolve().parents[5] / "infra" / "fixtures" / "structured"
DEFAULT_PROFILE_PATH = ROOT / "extraction-profile-f009-v1.json"


def load_extraction_profile(path: Path = DEFAULT_PROFILE_PATH) -> ExtractionProfile:
    return profile_from_mapping(json.loads(path.read_text(encoding="utf-8")))


def profile_from_mapping(payload: Mapping[str, Any]) -> ExtractionProfile:
    scope = payload["source_scope"]
    cursor = payload["stable_cursor"]
    return ExtractionProfile(
        profile_id=str(payload["profile_id"]),
        profile_version=str(payload["profile_version"]),
        tenant_id=str(payload["tenant_id"]),
        source_type=str(scope["source_type"]),
        asset_type=str(scope["asset_type"]),
        database=str(scope["database"]),
        schema_name=str(scope["schema_name"]),
        object_name=str(scope["object_name"]),
        approved_projection=tuple(str(item) for item in payload["approved_projection"]),
        denied_objects=tuple(str(item) for item in payload.get("denied_objects") or ()),
        cursor_field=str(cursor["field"]),
        cursor_ordering=str(cursor["ordering"]),
        expected_schema_fingerprint=str(payload["expected_schema_fingerprint"]),
        batch_size=int(payload["batch_size"]),
        statement_timeout_seconds=int(payload["statement_timeout_seconds"]),
        default_region=None
        if payload.get("default_region") is None
        else str(payload["default_region"]),
        allowed_json_paths=tuple(str(item) for item in payload.get("allowed_json_paths") or ()),
        normalization_ruleset_id=str(
            payload.get("normalization_ruleset_id") or "customer-normalize-f009-v1"
        ),
        normalization_ruleset_version=str(
            payload.get("normalization_ruleset_version") or "customer-normalize-f009-v1"
        ),
    )


class FileExtractionProfileCatalog:
    def __init__(self, path: Path = DEFAULT_PROFILE_PATH) -> None:
        self._profile = load_extraction_profile(path)

    def load_for(self, *, tenant_id: str, object_name: str) -> ExtractionProfile | None:
        profile = self._profile
        if profile.tenant_id != tenant_id:
            return None
        if profile.object_name != object_name:
            return None
        return profile
