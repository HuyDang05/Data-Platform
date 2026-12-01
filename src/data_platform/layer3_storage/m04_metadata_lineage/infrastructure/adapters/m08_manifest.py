from collections.abc import Iterable
from dataclasses import replace

from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    PublishedManifestCursorReaderV2,
    PublishedManifestCursorRequestV2,
    PublishedManifestLifecycleRequestV2,
    PublishedManifestReaderV2,
    PublishedManifestReadRequestV2,
)

from ...domain.manifests import ManifestEntry, ManifestIdentity, ManifestSnapshot, Omission
from ...ports.manifest_reader import FeedItem, FeedPage, PublicLifecycle


class M08ManifestAdapter:
    def __init__(self, reader: PublishedManifestReaderV2) -> None:
        self._reader = reader

    def read_exact(
        self, organization_id: str, manifest_id: str, version: int, checksum: str
    ) -> ManifestSnapshot:
        value = self._reader.read(
            PublishedManifestReadRequestV2(
                organization_id=organization_id,
                manifest_id=manifest_id,
                manifest_version=version,
                expected_content_checksum=checksum,
            )
        )
        if (value.organization_id, value.manifest_id, value.version, value.content_checksum) != (
            organization_id,
            manifest_id,
            version,
            checksum,
        ):
            raise ValueError("M08_MANIFEST_BINDING_MISMATCH")
        entries = merge_identical_entries(
            ManifestEntry(
                item.artifact_id,
                item.version,
                item.group_kind,
                item.checksum,
                item.accepted,
                group.applicable,
                item.producer_module,
                tuple(dict.fromkeys(item.source_reference_ids)),
                tuple(dict.fromkeys(item.evidence_reference_ids)),
            )
            for group in value.groups
            for item in group.entries
        )
        omissions = tuple(
            Omission(
                item.group_kind,
                item.target_id,
                item.reason_code,
                item.omitted_count,
                item.omitted_root,
            )
            for item in value.omissions
        )
        return ManifestSnapshot(
            ManifestIdentity(
                value.organization_id,
                value.scope_key,
                value.manifest_id,
                value.version,
                value.content_checksum,
            ),
            value.root_run_id,
            value.generation,
            value.lifecycle,
            value.completeness,
            value.quality_report_id,
            value.lineage_root,
            entries,
            omissions,
        )


def merge_identical_entries(entries: Iterable[ManifestEntry]) -> tuple[ManifestEntry, ...]:
    """Collapse entries that M08 lists more than once for the same artifact version.

    A content-addressed artifact (e.g. one L2-M06 semantic artifact) produced from several
    sources appears once per source with identical facts and only different source references.
    Such copies are merged with the union of their references so no lineage is lost. Copies
    that disagree on any fact are kept, and ``ManifestSnapshot`` rejects them as duplicates.
    """
    merged: dict[tuple[str, str, int], ManifestEntry] = {}
    conflicting: list[ManifestEntry] = []
    for entry in entries:
        key = (entry.group_kind, entry.artifact_id, entry.version)
        seen = merged.get(key)
        if seen is None:
            merged[key] = entry
        elif (seen.checksum, seen.accepted, seen.applicable, seen.producer_module) == (
            entry.checksum,
            entry.accepted,
            entry.applicable,
            entry.producer_module,
        ):
            merged[key] = replace(
                seen,
                source_reference_ids=tuple(
                    dict.fromkeys((*seen.source_reference_ids, *entry.source_reference_ids))
                ),
                evidence_reference_ids=tuple(
                    dict.fromkeys((*seen.evidence_reference_ids, *entry.evidence_reference_ids))
                ),
            )
        else:
            conflicting.append(entry)
    return (*merged.values(), *conflicting)


class M08ManifestFeedAdapter:
    """``ManifestFeed`` over the public L2-M08 published-manifest cursor."""

    def __init__(self, reader: PublishedManifestCursorReaderV2) -> None:
        self._reader = reader

    def list_published(self, organization_id: str, cursor: str | None, page_size: int) -> FeedPage:
        page = self._reader.list_published(
            PublishedManifestCursorRequestV2(
                organization_id=organization_id, cursor=cursor, page_size=page_size
            )
        )
        if page.organization_id != organization_id:
            raise ValueError("M08_FEED_ORGANIZATION_MISMATCH")
        return FeedPage(
            tuple(
                FeedItem(
                    item.manifest_id,
                    item.manifest_version,
                    item.content_checksum,
                    item.scope_key,
                    item.lifecycle,
                )
                for item in page.items
            ),
            page.next_cursor,
        )

    def read_lifecycles(
        self, organization_id: str, manifest_ids: tuple[str, ...]
    ) -> dict[str, tuple[int, PublicLifecycle]]:
        found: dict[str, tuple[int, PublicLifecycle]] = {}
        for start in range(0, len(manifest_ids), 100):
            page = self._reader.read_lifecycles(
                PublishedManifestLifecycleRequestV2(
                    organization_id=organization_id,
                    manifest_ids=manifest_ids[start : start + 100],
                )
            )
            if page.organization_id != organization_id:
                raise ValueError("M08_FEED_ORGANIZATION_MISMATCH")
            found.update(
                {item.manifest_id: (item.manifest_version, item.lifecycle) for item in page.items}
            )
        return found


__all__ = ["M08ManifestAdapter", "M08ManifestFeedAdapter", "merge_identical_entries"]
