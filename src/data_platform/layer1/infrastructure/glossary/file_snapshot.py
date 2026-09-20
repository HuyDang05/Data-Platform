"""File-backed closed taxonomy snapshot."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

from data_platform.layer1.application.ports.glossary_snapshot import (
    GlossarySnapshotRecord,
    GlossaryTermRecord,
)

DEFAULT_GLOSSARY_PATH = (
    Path(__file__).resolve().parents[5]
    / "infra"
    / "fixtures"
    / "classification"
    / "glossary-f005-v1.json"
)


class FileGlossarySnapshot:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_GLOSSARY_PATH
        self._record: GlossarySnapshotRecord | None = None

    def load(self) -> GlossarySnapshotRecord:
        if self._record is None:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
            terms = tuple(
                GlossaryTermRecord(
                    term_id=str(item["term_id"]),
                    term_name=str(item["term_name"]),
                    term_version=str(item["term_version"]),
                    kind=str(item["kind"]),
                    parent_term_id=item.get("parent_term_id"),
                    domain_term_id=item.get("domain_term_id"),
                    synonyms=tuple(item.get("synonyms") or ()),
                    abbreviations=tuple(item.get("abbreviations") or ()),
                    aliases=tuple(item.get("aliases") or ()),
                    compatible_asset_types=tuple(item.get("compatible_asset_types") or ()),
                    active=bool(item.get("active", True)),
                )
                for item in payload["terms"]
            )
            self._record = GlossarySnapshotRecord(
                snapshot_version=str(payload["snapshot_version"]),
                terms=terms,
            )
        return self._record

    def get_term(self, term_id: str) -> GlossaryTermRecord | None:
        return next((term for term in self.load().terms if term.term_id == term_id), None)

    def list_terms(self, *, kind: str | None = None) -> Sequence[GlossaryTermRecord]:
        terms = self.load().terms
        if kind is None:
            return terms
        return tuple(term for term in terms if term.kind == kind)
