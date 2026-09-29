"""Staging artifact writes. URIs and checksums only; no customer field values in SQL."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol
from uuid import UUID


class ArtifactStagingPort(Protocol):
    def write(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        kind: str,
        payload: bytes,
        content_type: str,
        step_id: UUID,
        sequence: int,
        attempt_number: int,
    ) -> Mapping[str, object]: ...

    def commit(self, *, tenant_id: str, run_id: UUID, artifact_id: UUID) -> None: ...

    def mark_orphan(self, *, tenant_id: str, run_id: UUID, artifact_id: UUID) -> None: ...

    def read(self, *, artifact_id: UUID) -> bytes: ...
