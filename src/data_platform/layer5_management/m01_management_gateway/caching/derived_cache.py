"""Durable cache of small values derived from **immutable** Layer 2 objects.

Some management views summarise objects that never change once written (sealed M05 batches,
immutable M06 artifact bodies).  Deriving them again after every API restart costs tens of seconds
of database reads, so the derivation is kept on local disk next to the entity-explorer snapshot.

Only derived metadata (identifiers, counts, checksums) is stored, never record or document content.
Entries are keyed by the immutable object identity, so a stale entry cannot exist; a corrupt or
unreadable file is ignored and rebuilt.
"""

from __future__ import annotations

import gzip
import json
import logging
import os
import re
import threading
from pathlib import Path
from typing import Any

_LOG = logging.getLogger(__name__)
_FORMAT = 1


class DerivedCache:
    """``(kind, organization) -> {key: value}`` maps, loaded lazily and saved atomically."""

    def __init__(self, root: Path | None) -> None:
        self._root = root
        self._lock = threading.Lock()
        self._maps: dict[tuple[str, str], dict[str, Any]] = {}

    def get(self, kind: str, organization_id: str, key: str) -> Any | None:
        with self._lock:
            return self._map(kind, organization_id).get(key)

    def put_many(self, kind: str, organization_id: str, values: dict[str, Any]) -> None:
        if not values:
            return
        with self._lock:
            target = self._map(kind, organization_id)
            target.update(values)
            snapshot = dict(target)
        self._save(kind, organization_id, snapshot)

    def _map(self, kind: str, organization_id: str) -> dict[str, Any]:
        key = (kind, organization_id)
        if key not in self._maps:
            self._maps[key] = self._load(kind, organization_id)
        return self._maps[key]

    def _path(self, kind: str, organization_id: str) -> Path | None:
        if self._root is None:
            return None
        safe = re.sub(r"[^A-Za-z0-9_.-]", "_", f"{kind}-{organization_id}") or "_"
        return self._root / f"{safe}.json.gz"

    def _load(self, kind: str, organization_id: str) -> dict[str, Any]:
        path = self._path(kind, organization_id)
        if path is None or not path.is_file():
            return {}
        try:
            with gzip.open(path, "rt", encoding="utf-8") as handle:
                body = json.load(handle)
        except (OSError, ValueError):
            _LOG.warning("derived cache unreadable; rebuilding", extra={"kind": kind})
            return {}
        if not isinstance(body, dict) or body.get("format") != _FORMAT:
            return {}
        values = body.get("values")
        return dict(values) if isinstance(values, dict) else {}

    def _save(self, kind: str, organization_id: str, values: dict[str, Any]) -> None:
        path = self._path(kind, organization_id)
        if path is None:
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
            with gzip.open(temporary, "wt", encoding="utf-8") as handle:
                json.dump({"format": _FORMAT, "values": values}, handle, separators=(",", ":"))
            os.replace(temporary, path)
        except OSError:
            # The cache is an optimisation: a read-only or full disk must not fail a request.
            _LOG.warning("derived cache not saved", extra={"kind": kind})
