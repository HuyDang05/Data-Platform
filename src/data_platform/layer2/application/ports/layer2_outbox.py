"""Layer 2 internal outbox port. Commands stay reference-only."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID


class Layer2Outbox(Protocol):
    def append_command(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        command_type: str,
        payload: Mapping[str, object],
        correlation_id: UUID,
    ) -> None: ...
