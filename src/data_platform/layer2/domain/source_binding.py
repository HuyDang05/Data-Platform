"""Layer 2 source binding identity. No passwords."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class SourceBinding:
    binding_id: str
    tenant_id: str
    source_id: UUID
    host_allowlist: tuple[str, ...]
    port: int
    database_allowlist: tuple[str, ...]
    schema_allowlist: tuple[str, ...]
    object_allowlist: tuple[str, ...]
    denied_objects: tuple[str, ...]
    role_alias: str
    secret_alias: str
