"""``L3-M02-VECTOR-ROOT-1``: canonical UTF-8 JSON (sorted keys, preserved arrays) + SHA-256.

M02 roots never replace owner checksums; they bind what M02 materialized in one page/artifact.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, is_dataclass
from enum import Enum
from hashlib import sha256
from typing import Any

ROOT_PROFILE = "L3-M02-VECTOR-ROOT-1"


def _canonical(value: Any) -> Any:
    if is_dataclass(value) and not isinstance(value, type):
        return _canonical(asdict(value))
    if isinstance(value, Mapping):
        return {str(key): _canonical(value[key]) for key in sorted(value, key=str)}
    if isinstance(value, (tuple, list)):
        return [_canonical(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("canonical roots cannot contain non-finite numbers")
        return repr(value)
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(f"unsupported canonical value: {type(value).__name__}")


def canonical_json(value: Any) -> bytes:
    return json.dumps(
        _canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def canonical_root(value: Any, *, profile: str = ROOT_PROFILE) -> str:
    if profile != ROOT_PROFILE:
        raise ValueError("unknown canonical root profile")
    return sha256(canonical_json({"profile": profile, "value": value})).hexdigest()


def item_tuple(
    item_kind: str, stable_id: str, version: int, owner_checksum: str, materialized_checksum: str
) -> tuple[str, str, int, str, str]:
    return (item_kind, stable_id, version, owner_checksum, materialized_checksum)


def page_root(
    *,
    organization_id: str,
    manifest_id: str,
    manifest_version: int,
    scope_key: str,
    group_kind: str,
    artifact_id: str,
    artifact_version: int,
    artifact_checksum: str,
    collection_root: str,
    profile_roots: Mapping[str, str | None],
    page_key: str,
    page_number: int,
    owner_page_checksum: str,
    items: Sequence[tuple[str, str, int, str, str]],
) -> str:
    """Root binding tenant, manifest/scope/group, artifact/collection, profiles, page and items."""
    return canonical_root(
        {
            "tenant": organization_id,
            "manifest": [manifest_id, manifest_version, scope_key, group_kind],
            "artifact": [artifact_id, artifact_version, artifact_checksum, collection_root],
            "profiles": dict(profile_roots),
            "page": [page_key, page_number, owner_page_checksum],
            "items": [list(item) for item in items],
        }
    )


def artifact_root(ordered_page_roots: Sequence[str]) -> str:
    """Artifact root: page roots in ascending page number."""
    return canonical_root({"pages": list(ordered_page_roots)})


__all__ = [
    "ROOT_PROFILE",
    "artifact_root",
    "canonical_json",
    "canonical_root",
    "item_tuple",
    "page_root",
]
