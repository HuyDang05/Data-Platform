"""Artifact/page lifecycle, immutable replay and conflict policy (BR05/BR06)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum

from .errors import IncompleteSet, IntegrityConflict
from .identities import GROUP_PRODUCER, ArtifactKey, PageKey, is_sha256


class ArtifactState(StrEnum):
    MATERIALIZING = "MATERIALIZING"
    VERIFIED = "VERIFIED"
    FAILED_INTEGRITY = "FAILED_INTEGRITY"


@dataclass(frozen=True, slots=True)
class VectorArtifactVersion:
    key: ArtifactKey
    group_kind: str
    producer_module: str
    expected_item_count: int
    collection_root: str
    profile_root: str | None
    state: ArtifactState = ArtifactState.MATERIALIZING
    verified_item_count: int | None = None
    verified_root: str | None = None
    failure_code: str | None = None

    def __post_init__(self) -> None:
        if GROUP_PRODUCER.get(self.group_kind) != self.producer_module:
            raise ValueError("only L2-M07 CHUNK_SETS/EMBEDDING_SETS may materialize")
        if self.expected_item_count < 1 or not is_sha256(self.collection_root):
            raise ValueError("artifact expected count/collection root is invalid")
        if (self.group_kind == "EMBEDDING_SETS") != (self.profile_root is not None):
            raise ValueError("embedding sets, and only they, pin a profile root")

    def bind(
        self, checksum: str, collection_root: str, count: int, profile_root: str | None
    ) -> None:
        """Same identity/version must keep every owner binding; anything else is a conflict."""
        if (
            checksum,
            collection_root,
            count,
            profile_root,
        ) != (
            self.key.artifact_checksum,
            self.collection_root,
            self.expected_item_count,
            self.profile_root,
        ):
            raise IntegrityConflict("artifact identity/version already bound to other checksums")

    def verify(self, item_count: int, root: str) -> VectorArtifactVersion:
        if self.state is not ArtifactState.MATERIALIZING:
            raise IntegrityConflict("artifact terminal state is immutable")
        if item_count != self.expected_item_count:
            raise IncompleteSet()
        return replace(
            self, state=ArtifactState.VERIFIED, verified_item_count=item_count, verified_root=root
        )

    def fail_integrity(self, code: str) -> VectorArtifactVersion:
        if self.state is ArtifactState.VERIFIED:
            raise IntegrityConflict("a verified artifact cannot be failed later")
        return replace(self, state=ArtifactState.FAILED_INTEGRITY, failure_code=code)


@dataclass(frozen=True, slots=True)
class PageReceipt:
    """Local page receipt; it commits in the same transaction as the page content."""

    key: PageKey
    page_number: int
    owner_page_checksum: str
    item_count: int
    item_root: str
    inserted_count: int
    unchanged_count: int
    reference_receipt_id: str
    reference_receipt_checksum: str
    idempotency_key_hash: str
    committed_at: datetime
    correlation_id: str

    def __post_init__(self) -> None:
        if self.item_count < 1 or self.inserted_count + self.unchanged_count != self.item_count:
            raise ValueError("page receipt counts do not reconcile")
        if self.page_number < 1:
            raise ValueError("page number must be positive")


def resolve_replay(prior: PageReceipt | None, candidate: PageReceipt) -> PageReceipt | None:
    """Exact replay returns the prior effect; same page key with other content conflicts."""
    if prior is None:
        return None
    if prior.key != candidate.key:
        return None
    if (
        prior.owner_page_checksum,
        prior.item_root,
        prior.item_count,
        prior.page_number,
    ) != (
        candidate.owner_page_checksum,
        candidate.item_root,
        candidate.item_count,
        candidate.page_number,
    ):
        raise IntegrityConflict("page identity already committed with other content")
    return prior


def reconcile_pages(
    artifact: VectorArtifactVersion, receipts: tuple[PageReceipt, ...]
) -> tuple[int, tuple[int, ...]]:
    """Committed item count and the missing page numbers (gaps below the highest page)."""
    numbers = sorted(receipt.page_number for receipt in receipts)
    if len(numbers) != len(set(numbers)):
        raise IntegrityConflict("two page keys claim one page number")
    count = sum(receipt.item_count for receipt in receipts)
    if count > artifact.expected_item_count:
        raise IntegrityConflict("committed pages exceed the artifact item count")
    highest = numbers[-1] if numbers else 0
    missing = tuple(sorted(set(range(1, highest + 1)) - set(numbers)))
    return count, missing


__all__ = [
    "ArtifactState",
    "PageReceipt",
    "VectorArtifactVersion",
    "reconcile_pages",
    "resolve_replay",
]
