"""Protocol for final durable publication V3."""

from typing import Protocol

from data_platform.layer2.contracts.v3 import (
    ArtifactReceiptV3,
    BatchCommitReceiptV3,
    FinalPublicationCommitRequestV3,
    PublicationLifecycleCommandV3,
)


class Layer3PublicationV3(Protocol):
    def prepare_commit(self, request: FinalPublicationCommitRequestV3) -> BatchCommitReceiptV3: ...
    def get_commit_status(
        self, organization_id: str, publication_key: str
    ) -> BatchCommitReceiptV3 | None: ...
    def read_receipts(
        self,
        organization_id: str,
        publication_key: str,
        cursor: str | None = None,
        limit: int = 500,
    ) -> tuple[tuple[ArtifactReceiptV3, ...], str | None]: ...
    def apply_lifecycle(self, command: PublicationLifecycleCommandV3) -> None: ...
    def resolve_manifest_binding(
        self, organization_id: str, publication_key: str
    ) -> BatchCommitReceiptV3 | None: ...


__all__ = ["Layer3PublicationV3"]
