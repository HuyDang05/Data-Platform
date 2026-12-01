from dataclasses import dataclass
from typing import Literal, Protocol

from ..domain.manifests import ManifestSnapshot

PublicLifecycle = Literal["PUBLISHED", "SUPERSEDED", "REVOKED"]


class ManifestReader(Protocol):
    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot: ...


@dataclass(frozen=True, slots=True)
class FeedItem:
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    scope_key: str
    lifecycle: PublicLifecycle


@dataclass(frozen=True, slots=True)
class FeedPage:
    items: tuple[FeedItem, ...]
    #: Resume position after the last item; ``None`` only when the page is empty.
    next_cursor: str | None


class ManifestFeed(Protocol):
    """The owner's published-manifest cursor (L2-M08), read for reconciliation."""

    def list_published(
        self, organization_id: str, cursor: str | None, page_size: int
    ) -> FeedPage: ...

    def read_lifecycles(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, PublicLifecycle]]: ...


__all__ = ["FeedItem", "FeedPage", "ManifestFeed", "ManifestReader", "PublicLifecycle"]
