"""Artifact completion: counts, page roots, owner collection roots and missing pages (BR05/BR06)."""

from __future__ import annotations

from dataclasses import dataclass

from data_platform.layer3_storage.m02_vector_index.domain.canonicalization import artifact_root
from data_platform.layer3_storage.m02_vector_index.domain.identities import ArtifactKey
from data_platform.layer3_storage.m02_vector_index.domain.materialization import (
    ArtifactState,
    PageReceipt,
    reconcile_pages,
)
from data_platform.layer3_storage.m02_vector_index.ports import (
    OwnerRootVerifier,
    ReconciliationRepository,
)

_ROW_KINDS = {"DENSE": "DENSE", "LEXICAL": "LEXICAL"}


@dataclass(frozen=True, slots=True)
class ReconciliationOutcome:
    state: str
    committed_count: int
    expected_count: int
    missing_pages: tuple[int, ...]
    artifact_root: str | None
    owner_root_verified: bool | None


class ReconcileArtifact:
    """Promote MATERIALIZING → VERIFIED only when every page and the owner root reconcile."""

    def __init__(
        self, repository: ReconciliationRepository, owner_roots: OwnerRootVerifier
    ) -> None:
        self._repository = repository
        self._owner_roots = owner_roots

    def execute(self, key: ArtifactKey) -> ReconciliationOutcome:
        artifact = self._repository.get_artifact(
            key.organization_id, key.artifact_id, key.artifact_version
        )
        if artifact is None:
            return ReconciliationOutcome("MATERIALIZING", 0, 0, (), None, None)
        receipts = self._repository.list_page_receipts(artifact.key)
        # Pages of one artifact may be replayed under several manifests: count each page once.
        unique: dict[int, PageReceipt] = {}
        for receipt in receipts:
            unique.setdefault(receipt.page_number, receipt)
        ordered = tuple(unique[number] for number in sorted(unique))
        count, missing = reconcile_pages(artifact, ordered)
        if artifact.state is not ArtifactState.MATERIALIZING:
            return ReconciliationOutcome(
                artifact.state.value,
                count,
                artifact.expected_item_count,
                missing,
                artifact.verified_root,
                None,
            )
        if count != artifact.expected_item_count or missing:
            return ReconciliationOutcome(
                "MATERIALIZING", count, artifact.expected_item_count, missing, None, None
            )
        items = self._repository.list_artifact_items(artifact.key)
        if len(items) != artifact.expected_item_count:
            failed = artifact.fail_integrity("L3-M02-INCOMPLETE-SET")
            self._repository.save_artifact_state(failed)
            return ReconciliationOutcome(
                failed.state.value, count, artifact.expected_item_count, missing, None, False
            )
        rows = sorted(
            (item for item in items if item.item_kind in _ROW_KINDS),
            key=lambda item: item.ordinal,
        )
        profile_kind = rows[0].item_kind if rows else None
        verified = self._owner_roots.verify(
            group_kind=artifact.group_kind,
            profile_kind=profile_kind,
            ordered_owner_checksums=tuple(item.owner_checksum for item in rows),
            collection_root=artifact.collection_root,
        )
        if verified is False:
            failed = artifact.fail_integrity("L3-M02-INTEGRITY-CONFLICT")
            self._repository.save_artifact_state(failed)
            return ReconciliationOutcome(
                failed.state.value, count, artifact.expected_item_count, missing, None, False
            )
        root = artifact_root([receipt.item_root for receipt in ordered])
        promoted = artifact.verify(count, root)
        self._repository.save_artifact_state(promoted)
        return ReconciliationOutcome(
            promoted.state.value, count, artifact.expected_item_count, (), root, verified
        )


__all__ = ["ReconcileArtifact", "ReconciliationOutcome"]
