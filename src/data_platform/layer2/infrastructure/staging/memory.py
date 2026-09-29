"""In-memory artifact staging for F009 tests. Does not persist customer rows in Layer 2 SQL."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
from uuid import UUID, uuid4

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode


class MemoryArtifactStaging:
    def __init__(
        self,
        *,
        remaining_failures: int = 0,
        checksum_mismatch: bool = False,
    ) -> None:
        self.objects: dict[UUID, dict[str, object]] = {}
        self.write_calls = 0
        self.commit_calls = 0
        self.orphan_ids: list[UUID] = []
        self.remaining_failures = remaining_failures
        self.checksum_mismatch = checksum_mismatch

    def write(
        self,
        *,
        tenant_id: str,
        run_id: UUID,
        kind: str,
        payload: bytes,
        content_type: str,
        step_id: UUID,
        sequence: int,
        attempt_number: int,
    ) -> Mapping[str, object]:
        self.write_calls += 1
        if self.remaining_failures > 0:
            self.remaining_failures -= 1
            raise Layer2Error(
                Layer2ErrorCode.L2_ARTIFACT_WRITE_FAILED,
                "Artifact store is temporarily unavailable",
                retryable=True,
            )
        checksum = sha256(payload).hexdigest()
        if self.checksum_mismatch:
            raise Layer2Error(
                Layer2ErrorCode.L2_ARTIFACT_CHECKSUM_MISMATCH,
                "Staged object checksum does not match the payload",
            )
        artifact_id = uuid4()
        key = (
            f"layer2/structured/{tenant_id}/{run_id}/{step_id}/"
            f"{attempt_number}/{sequence}/{checksum}.ndjson"
        )
        row = {
            "artifact_id": artifact_id,
            "tenant_id": tenant_id,
            "run_id": run_id,
            "step_id": step_id,
            "kind": kind,
            "uri": f"memory://{key}",
            "checksum_sha256": checksum,
            "size_bytes": len(payload),
            "content_type": content_type,
            "sequence": sequence,
            "attempt_number": attempt_number,
            "state": "WRITTEN",
            "payload": payload,
        }
        self.objects[artifact_id] = row
        return dict(row)

    def commit(self, *, tenant_id: str, run_id: UUID, artifact_id: UUID) -> None:
        del tenant_id, run_id
        row = self.objects.get(artifact_id)
        if row is None:
            return
        row["state"] = "COMMITTED"
        self.commit_calls += 1

    def mark_orphan(self, *, tenant_id: str, run_id: UUID, artifact_id: UUID) -> None:
        del tenant_id, run_id
        row = self.objects.get(artifact_id)
        if row is None:
            return
        row["state"] = "ORPHAN"
        self.orphan_ids.append(artifact_id)

    def read(self, *, artifact_id: UUID) -> bytes:
        row = self.objects.get(artifact_id)
        if row is None:
            raise Layer2Error(
                Layer2ErrorCode.L2_NORMALIZATION_FAILED,
                "Extracted artifact payload is missing",
            )
        payload = row.get("payload")
        if not isinstance(payload, (bytes, bytearray)):
            raise Layer2Error(
                Layer2ErrorCode.L2_NORMALIZATION_FAILED,
                "Extracted artifact payload is missing",
            )
        return bytes(payload)

    def uncommitted(self, run_id: UUID) -> list[UUID]:
        return [
            artifact_id
            for artifact_id, row in self.objects.items()
            if row["run_id"] == run_id and row["state"] == "WRITTEN"
        ]
