"""Read-only glossary snapshot port for closed taxonomy matching."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class GlossaryTermRecord:
    term_id: str
    term_name: str
    term_version: str
    kind: str
    parent_term_id: str | None
    domain_term_id: str | None
    synonyms: tuple[str, ...]
    abbreviations: tuple[str, ...]
    aliases: tuple[str, ...]
    compatible_asset_types: tuple[str, ...]
    active: bool


@dataclass(frozen=True, slots=True)
class GlossarySnapshotRecord:
    snapshot_version: str
    terms: tuple[GlossaryTermRecord, ...]


class GlossarySnapshot(Protocol):
    def load(self) -> GlossarySnapshotRecord: ...

    def get_term(self, term_id: str) -> GlossaryTermRecord | None: ...

    def list_terms(self, *, kind: str | None = None) -> Sequence[GlossaryTermRecord]: ...
