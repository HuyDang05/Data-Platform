from hashlib import sha256

from data_platform.layer2.chunking_embedding.application.commands.stage_vector_shard import (
    stage_vector_shard,
)
from data_platform.layer2.chunking_embedding.domain.vectors import canonicalize_vector
from data_platform.layer2.chunking_embedding.ports.artifacts import ArtifactReceipt


class MemoryArtifacts:
    def __init__(self) -> None:
        self.payload = b""

    def stage(
        self,
        *,
        organization_id: str,
        purpose: str,
        payload: bytes,
        plaintext_checksum: str,
    ) -> ArtifactReceipt:
        self.payload = payload
        return ArtifactReceipt(
            "ref", plaintext_checksum, sha256(b"encrypted").hexdigest(), len(payload), "key"
        )

    def open(self, *, organization_id: str, artifact_ref: str) -> bytes:
        return self.payload

    def verify(self, receipt: ArtifactReceipt) -> bool:
        return receipt.plaintext_checksum == sha256(self.payload).hexdigest()


def test_vector_shard_receipt_and_row_mapping() -> None:
    artifacts = MemoryArtifacts()
    receipt, sidecar = stage_vector_shard(
        organization_id="org",
        rows=(("b", canonicalize_vector((0.0, 1.0), 2)), ("a", canonicalize_vector((1.0, 0.0), 2))),
        artifacts=artifacts,
    )
    assert receipt.byte_count == 16
    assert [item[0] for item in sidecar] == ["a", "b"]
