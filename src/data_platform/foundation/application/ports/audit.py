"""Application-owned append-only audit port."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol


class AuditAppender(Protocol):
    """Persist one sanitized audit event without update/delete capabilities."""

    def append(self, event: Mapping[str, object]) -> None:
        """Append one immutable audit fact."""
        ...
