"""File-backed intake policy and reader directory."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[5] / "infra" / "fixtures" / "intake"
DEFAULT_POLICY_PATH = ROOT / "intake-policy-f008-v1.json"
DEFAULT_READERS_PATH = ROOT / "readers-f008-v1.json"


@dataclass(frozen=True, slots=True)
class IntakePolicy:
    policy_id: str
    policy_version: str
    allow_trust_states: tuple[str, ...]
    queue_plan_statuses: tuple[str, ...]
    allowed_source_types: tuple[str, ...]
    allowed_asset_types: tuple[str, ...]
    allowed_processors: tuple[str, ...]
    unsupported_processors: tuple[str, ...]
    event_hash_algorithm: str
    workflow_definition_version: str
    max_plan_read_attempts: int


@dataclass(frozen=True, slots=True)
class ReaderRecord:
    actor_id: str
    tenant_id: str
    scopes: tuple[str, ...]
    active: bool


def _load_object(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain an object")
    return cast(dict[str, Any], payload)


class FileIntakePolicy:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_POLICY_PATH

    def load(self) -> IntakePolicy:
        raw = _load_object(self._path)
        return IntakePolicy(
            policy_id=str(raw["policy_id"]),
            policy_version=str(raw["policy_version"]),
            allow_trust_states=tuple(str(item) for item in raw.get("allow_trust_states") or ()),
            queue_plan_statuses=tuple(str(item) for item in raw.get("queue_plan_statuses") or ()),
            allowed_source_types=tuple(str(item) for item in raw.get("allowed_source_types") or ()),
            allowed_asset_types=tuple(str(item) for item in raw.get("allowed_asset_types") or ()),
            allowed_processors=tuple(str(item) for item in raw.get("allowed_processors") or ()),
            unsupported_processors=tuple(
                str(item) for item in raw.get("unsupported_processors") or ()
            ),
            event_hash_algorithm=str(raw.get("event_hash_algorithm") or ""),
            workflow_definition_version=str(raw.get("workflow_definition_version") or ""),
            max_plan_read_attempts=int(raw["max_plan_read_attempts"] or 2),
        )


class FileReaderDirectory:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_READERS_PATH
        self._cache: tuple[ReaderRecord, ...] | None = None

    def list_readers(self) -> Sequence[ReaderRecord]:
        if self._cache is not None:
            return self._cache
        raw = _load_object(self._path).get("readers")
        if not isinstance(raw, list):
            raise ValueError("readers must be a list")
        records = tuple(
            ReaderRecord(
                actor_id=str(item["actor_id"]),
                tenant_id=str(item["tenant_id"]),
                scopes=tuple(str(scope) for scope in item.get("scopes") or ()),
                active=bool(item.get("active", True)),
            )
            for item in raw
            if isinstance(item, dict)
        )
        self._cache = records
        return records

    def can_read_run(self, *, actor_id: str, tenant_id: str) -> bool:
        return any(
            reader.actor_id == actor_id
            and reader.tenant_id == tenant_id
            and reader.active
            and "layer2:run:read" in reader.scopes
            for reader in self.list_readers()
        )
