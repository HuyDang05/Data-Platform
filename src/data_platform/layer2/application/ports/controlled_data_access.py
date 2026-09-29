"""Read-only controlled source access. Adapters must not import Layer 1 internals."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol
from uuid import UUID


class ControlledDataAccessPort(Protocol):
    def preflight(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        object_name: str,
        projected_columns: Sequence[str],
    ) -> Mapping[str, object]: ...

    def fetch_keyset_page(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        cursor_after: str | None,
        batch_size: int,
    ) -> Mapping[str, object]: ...
