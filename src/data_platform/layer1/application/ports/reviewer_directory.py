"""Seeded reviewer directory. Not an identity provider."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class ReviewerRecord:
    actor_id: str
    roles: tuple[str, ...]
    domains: tuple[str, ...]
    active: bool
    can_reassign: bool = False


class ReviewerDirectory(Protocol):
    def get_reviewer(self, actor_id: str) -> ReviewerRecord | None: ...

    def list_reviewers(self) -> Sequence[ReviewerRecord]: ...
