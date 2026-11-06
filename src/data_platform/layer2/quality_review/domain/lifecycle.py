"""Manifest head compare-and-swap and publication/cancel ordering."""

from dataclasses import dataclass, replace

from .errors import ConflictError


@dataclass(frozen=True, slots=True)
class ManifestHead:
    organization_id: str
    scope_key: str
    manifest_id: str | None
    revision: int = 0

    def advance(self, manifest_id: str, expected_revision: int) -> "ManifestHead":
        if expected_revision != self.revision:
            raise ConflictError("manifest head revision conflict")
        return replace(self, manifest_id=manifest_id, revision=self.revision + 1)


def publish_allowed(active_generation: int, expected_generation: int, cancelled: bool) -> None:
    if cancelled or active_generation != expected_generation:
        raise ConflictError("publication generation/cancel fence conflict")


__all__ = ["ManifestHead", "publish_allowed"]
