"""File-backed publication policy, mapping, and publisher directory."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[5] / "infra" / "fixtures" / "publication"
DEFAULT_POLICY_PATH = ROOT / "publication-policy-f007-v1.json"
DEFAULT_MAPPING_PATH = ROOT / "catalog-mapping-f007-v1.json"
DEFAULT_PUBLISHERS_PATH = ROOT / "publishers-f007-v1.json"


@dataclass(frozen=True, slots=True)
class PublicationPolicy:
    policy_version: str
    allow_verified: bool
    allow_provisional: bool
    etag_conflict_overwrite: bool
    require_approved_glossary: bool
    missing_runs_before_deprecate: int = 3
    bidirectional_fields: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PublisherRecord:
    actor_id: str
    tenant_id: str
    scopes: tuple[str, ...]
    active: bool
    can_retry_failed: bool = False


def _load_object(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain an object")
    return cast(dict[str, Any], payload)


class FilePublicationPolicy:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_POLICY_PATH

    def load(self) -> PublicationPolicy:
        raw = _load_object(self._path)
        return PublicationPolicy(
            policy_version=str(raw["policy_version"]),
            allow_verified=bool(raw.get("allow_verified", True)),
            allow_provisional=bool(raw.get("allow_provisional", False)),
            etag_conflict_overwrite=bool(raw.get("etag_conflict_overwrite", False)),
            require_approved_glossary=bool(raw.get("require_approved_glossary", True)),
            missing_runs_before_deprecate=int(raw.get("missing_runs_before_deprecate", 3)),
            bidirectional_fields=tuple(
                str(item) for item in (raw.get("bidirectional_fields") or ())
            ),
        )


class FileCatalogMapping:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_MAPPING_PATH

    def load(self) -> Mapping[str, Any]:
        return _load_object(self._path)

    def is_supported(self, asset_type: str) -> bool:
        types = self.load().get("asset_types")
        if not isinstance(types, dict):
            return False
        entry = types.get(self.mapping_key(asset_type))
        if not isinstance(entry, dict):
            return False
        return bool(entry.get("supported"))

    def mapping_key(self, asset_type: str) -> str:
        aliases = {
            "PDF_DOCUMENT": "PDF",
            "API_OPERATION": "REST_OPERATION",
        }
        return aliases.get(asset_type, asset_type)

    def catalog_kind(self, asset_type: str) -> str:
        types = self.load().get("asset_types")
        if not isinstance(types, dict):
            return "TABLE"
        entry = types.get(self.mapping_key(asset_type))
        if not isinstance(entry, dict):
            return "TABLE"
        return str(entry.get("catalog_kind") or "TABLE")

    def mapping_version(self) -> str:
        return str(self.load()["mapping_version"])

    def recommended_processors(self, asset_type: str) -> tuple[str, ...]:
        types = self.load().get("asset_types")
        if not isinstance(types, dict):
            return ()
        entry = types.get(self.mapping_key(asset_type))
        if not isinstance(entry, dict):
            return ()
        raw = entry.get("recommended_processors") or ()
        if not isinstance(raw, list):
            return ()
        return tuple(str(item) for item in raw)

    def auto_invoke(self, asset_type: str) -> bool:
        types = self.load().get("asset_types")
        if not isinstance(types, dict):
            return False
        entry = types.get(self.mapping_key(asset_type))
        if not isinstance(entry, dict):
            return False
        return bool(entry.get("auto_invoke", False))

    def safety_policy(self, asset_type: str) -> str | None:
        types = self.load().get("asset_types")
        if not isinstance(types, dict):
            return None
        entry = types.get(self.mapping_key(asset_type))
        if not isinstance(entry, dict):
            return None
        raw = entry.get("safety_policy")
        return None if raw is None else str(raw)


class FilePublisherDirectory:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_PUBLISHERS_PATH
        self._cache: tuple[PublisherRecord, ...] | None = None

    def list_publishers(self) -> Sequence[PublisherRecord]:
        if self._cache is not None:
            return self._cache
        raw = _load_object(self._path).get("publishers")
        if not isinstance(raw, list):
            raise ValueError("publishers must be a list")
        records: list[PublisherRecord] = []
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("publisher must be an object")
            row = cast(dict[str, Any], item)
            records.append(
                PublisherRecord(
                    actor_id=str(row["actor_id"]),
                    tenant_id=str(row["tenant_id"]),
                    scopes=tuple(str(scope) for scope in row.get("scopes") or ()),
                    active=bool(row.get("active", True)),
                    can_retry_failed=bool(row.get("can_retry_failed", False)),
                )
            )
        self._cache = tuple(records)
        return self._cache

    def get_publisher(self, actor_id: str) -> PublisherRecord | None:
        return next((item for item in self.list_publishers() if item.actor_id == actor_id), None)

    def can_publish(self, actor_id: str, tenant_id: str) -> bool:
        publisher = self.get_publisher(actor_id)
        return (
            publisher is not None
            and publisher.active
            and publisher.tenant_id == tenant_id
            and "catalog:publish" in publisher.scopes
        )

    def can_retry_failed(self, actor_id: str, tenant_id: str) -> bool:
        publisher = self.get_publisher(actor_id)
        return self.can_publish(actor_id, tenant_id) and bool(
            publisher is not None and publisher.can_retry_failed
        )
