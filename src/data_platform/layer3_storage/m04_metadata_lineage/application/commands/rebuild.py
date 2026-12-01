from ...domain.errors import RebuildNotPossibleError
from ...ports.manifest_reader import ManifestReader


class RebuildPreflight:
    def __init__(self, reader: ManifestReader) -> None:
        self._reader = reader

    def require_retained(self, references: tuple[tuple[str, str, int, str], ...]) -> None:
        for organization_id, manifest_id, version, checksum in references:
            try:
                self._reader.read_exact(organization_id, manifest_id, version, checksum)
            except (LookupError, ValueError) as error:
                raise RebuildNotPossibleError() from error


__all__ = ["RebuildPreflight"]
