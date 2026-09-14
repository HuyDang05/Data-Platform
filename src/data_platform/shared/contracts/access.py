"""Neutral authorized access context shared across platform owners."""

from __future__ import annotations

import re
from dataclasses import dataclass
from uuid import UUID

_SCOPED_ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")


@dataclass(frozen=True, slots=True)
class AccessContext:
    """Server-authorized identity and correlation context for one command or query."""

    environment_id: str
    tenant_id: str
    actor_id: str
    correlation_id: UUID

    def __post_init__(self) -> None:
        for name in ("environment_id", "tenant_id", "actor_id"):
            value = getattr(self, name)
            if _SCOPED_ID.fullmatch(value) is None:
                raise ValueError(f"{name} must be a scoped identifier")
