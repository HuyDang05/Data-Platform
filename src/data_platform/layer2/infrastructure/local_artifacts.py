"""Replaceable filesystem artifact sink for development and checkpoint verification only."""

from hashlib import sha256
from pathlib import Path

from data_platform.layer2.contracts.v1 import (
    ArtifactReceiptV1,
    CommitArtifactRequestV1,
    StageArtifactRequestV1,
)


class LocalArtifactSinkError(ValueError):
    """Fail-closed local sink error containing no artifact content."""


class LocalArtifactSinkAdapter:
    """Development adapter; not a Layer 3 production implementation or durable catalog."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def stage(self, request: StageArtifactRequestV1, content: bytes) -> ArtifactReceiptV1:
        if len(content) != request.size_bytes:
            raise LocalArtifactSinkError("L2-ARTIFACT-SIZE-MISMATCH")
        if sha256(content).hexdigest() != request.artifact.checksum_sha256:
            raise LocalArtifactSinkError("L2-ARTIFACT-CHECKSUM-MISMATCH")
        target = self._path(request.context.organization_id, request.idempotency_key, "staged")
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != content:
            raise LocalArtifactSinkError("L2-ARTIFACT-IDEMPOTENCY-CONFLICT")
        if not target.exists():
            target.write_bytes(content)
        return self._stage_receipt(request)

    def commit(self, request: CommitArtifactRequestV1) -> ArtifactReceiptV1:
        if request.stage_receipt_id != self._receipt_id("STAGED", request.idempotency_key):
            raise LocalArtifactSinkError("L2-ARTIFACT-STAGE-RECEIPT-MISMATCH")
        staged = self._path(request.context.organization_id, request.idempotency_key, "staged")
        committed = self._path(
            request.context.organization_id, request.idempotency_key, "committed"
        )
        if not staged.is_file() and not committed.is_file():
            raise LocalArtifactSinkError("L2-ARTIFACT-NOT-STAGED")
        if staged.is_file():
            content = staged.read_bytes()
            if sha256(content).hexdigest() != request.artifact.checksum_sha256:
                raise LocalArtifactSinkError("L2-ARTIFACT-CHECKSUM-MISMATCH")
            committed.parent.mkdir(parents=True, exist_ok=True)
            staged.replace(committed)
        return ArtifactReceiptV1(
            receipt_id=self._receipt_id("COMMITTED", request.idempotency_key),
            state="COMMITTED",
            organization_id=request.context.organization_id,
            artifact=request.artifact,
            idempotency_key=request.idempotency_key,
            storage_uri=f"local-artifact://committed/{request.idempotency_key}",
        )

    def _path(self, organization_id: str, key: str, state: str) -> Path:
        organization_hash = sha256(organization_id.encode()).hexdigest()
        target = (self._root / organization_hash / state / f"{key}.bin").resolve()
        if self._root not in target.parents:
            raise LocalArtifactSinkError("L2-ARTIFACT-PATH-DENIED")
        return target

    def _stage_receipt(self, request: StageArtifactRequestV1) -> ArtifactReceiptV1:
        return ArtifactReceiptV1(
            receipt_id=self._receipt_id("STAGED", request.idempotency_key),
            state="STAGED",
            organization_id=request.context.organization_id,
            artifact=request.artifact,
            idempotency_key=request.idempotency_key,
            storage_uri=f"local-artifact://staged/{request.idempotency_key}",
        )

    @staticmethod
    def _receipt_id(state: str, key: str) -> str:
        return sha256(f"layer2-local-artifact-v1\n{state}\n{key}".encode()).hexdigest()


__all__ = ["LocalArtifactSinkAdapter", "LocalArtifactSinkError"]
