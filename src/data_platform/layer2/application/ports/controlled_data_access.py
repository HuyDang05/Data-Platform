"""Read-only controlled source access. Adapters must not import Layer 1 internals."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID

from data_platform.layer2.domain.extraction_profile import ExtractionProfile


class ControlledDataAccessPort(Protocol):
    def inspect_schema(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        schema_name: str,
        object_name: str,
    ) -> Mapping[str, str]: ...

    def fetch_keyset_page(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        binding_id: str,
        profile: ExtractionProfile,
        cursor_after: str | None,
        batch_size: int,
    ) -> Mapping[str, object]: ...
