"""Layer 2 source bindings. Passwords are never stored in this snapshot."""

from __future__ import annotations

import json
from pathlib import Path
from uuid import UUID

from data_platform.layer2.domain.source_binding import SourceBinding

ROOT = Path(__file__).resolve().parents[5] / "infra" / "fixtures" / "structured"
DEFAULT_BINDINGS_PATH = ROOT / "source-bindings-f009-v1.json"


def load_source_bindings(path: Path = DEFAULT_BINDINGS_PATH) -> tuple[SourceBinding, ...]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    bindings: list[SourceBinding] = []
    for item in payload["bindings"]:
        bindings.append(
            SourceBinding(
                binding_id=str(item["binding_id"]),
                tenant_id=str(item["tenant_id"]),
                source_id=UUID(str(item["source_id"])),
                host_allowlist=tuple(str(host) for host in item["host_allowlist"]),
                port=int(item["port"]),
                database_allowlist=tuple(str(name) for name in item["database_allowlist"]),
                schema_allowlist=tuple(str(name) for name in item["schema_allowlist"]),
                object_allowlist=tuple(str(name) for name in item["object_allowlist"]),
                denied_objects=tuple(str(name) for name in item.get("denied_objects") or ()),
                role_alias=str(item["role_alias"]),
                secret_alias=str(item["secret_alias"]),
            )
        )
    return tuple(bindings)


class FileSourceBindingCatalog:
    def __init__(self, path: Path = DEFAULT_BINDINGS_PATH) -> None:
        self._bindings = load_source_bindings(path)

    def find(self, *, tenant_id: str, source_id: UUID) -> SourceBinding | None:
        for binding in self._bindings:
            if binding.tenant_id == tenant_id and binding.source_id == source_id:
                return binding
        return None
