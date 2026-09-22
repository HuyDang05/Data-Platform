"""File-backed reviewer directory seed."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any, cast

from data_platform.layer1.application.ports.reviewer_directory import ReviewerRecord

DEFAULT_DIRECTORY_PATH = (
    Path(__file__).resolve().parents[5] / "infra" / "fixtures" / "review" / "reviewers-f006-v1.json"
)


class FileReviewerDirectory:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or DEFAULT_DIRECTORY_PATH
        self._cache: tuple[ReviewerRecord, ...] | None = None

    def list_reviewers(self) -> Sequence[ReviewerRecord]:
        if self._cache is not None:
            return self._cache
        payload = json.loads(self._path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("reviewer directory must be an object")
        raw = payload.get("reviewers")
        if not isinstance(raw, list):
            raise ValueError("reviewers must be a list")
        records: list[ReviewerRecord] = []
        for item in raw:
            if not isinstance(item, dict):
                raise ValueError("reviewer must be an object")
            row = cast(dict[str, Any], item)
            records.append(
                ReviewerRecord(
                    actor_id=str(row["actor_id"]),
                    roles=tuple(str(role) for role in row.get("roles") or ()),
                    domains=tuple(str(domain) for domain in row.get("domains") or ()),
                    active=bool(row.get("active", True)),
                    can_reassign=bool(row.get("can_reassign", False)),
                )
            )
        self._cache = tuple(records)
        return self._cache

    def get_reviewer(self, actor_id: str) -> ReviewerRecord | None:
        return next((item for item in self.list_reviewers() if item.actor_id == actor_id), None)
