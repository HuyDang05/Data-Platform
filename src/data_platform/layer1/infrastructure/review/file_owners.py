"""File-backed owner, steward, and retention catalog for F006 edits."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

from data_platform.layer1.domain.review_decision import ControlledVocabulary
from data_platform.layer1.infrastructure.glossary.file_snapshot import FileGlossarySnapshot

DEFAULT_OWNERS_PATH = (
    Path(__file__).resolve().parents[5]
    / "infra"
    / "fixtures"
    / "review"
    / "owners-retention-f006-v1.json"
)


class FileOwnersRetention:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_OWNERS_PATH
        self._payload: dict[str, Any] | None = None

    def load(self) -> dict[str, Any]:
        if self._payload is not None:
            return self._payload
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("owners-retention snapshot must be an object")
        self._payload = payload
        return payload


def load_controlled_vocabulary(
    *,
    glossary: FileGlossarySnapshot | None = None,
    owners: FileOwnersRetention | None = None,
) -> ControlledVocabulary:
    snapshot = (glossary or FileGlossarySnapshot()).load()
    catalog = (owners or FileOwnersRetention()).load()
    teams = catalog.get("owner_teams") or ()
    stewards = catalog.get("stewards") or ()
    policies = catalog.get("retention_policies") or ()
    return ControlledVocabulary(
        glossary_term_ids=frozenset(
            term.term_id for term in snapshot.terms if term.active
        ),
        owner_team_ids=frozenset(
            str(cast(dict[str, Any], item)["owner_team_id"])
            for item in teams
            if isinstance(item, dict)
        ),
        steward_ids=frozenset(
            str(cast(dict[str, Any], item)["steward_id"])
            for item in stewards
            if isinstance(item, dict)
        ),
        retention_policy_ids=frozenset(
            str(cast(dict[str, Any], item)["retention_policy_id"])
            for item in policies
            if isinstance(item, dict)
        ),
    )
