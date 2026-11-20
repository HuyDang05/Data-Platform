from typing import Protocol

from ..domain.manifests import ManifestSnapshot


class ManifestReader(Protocol):
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot: ...


class ManifestCursorReader(Protocol):
    def list_references(
        self, organization_id: str, cursor: str | None, page_size: int
    ) -> tuple[tuple[tuple[str, int, str], ...], str | None]: ...


__all__ = ["ManifestCursorReader", "ManifestReader"]
