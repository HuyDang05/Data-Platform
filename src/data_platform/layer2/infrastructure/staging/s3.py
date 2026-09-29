"""S3/MinIO staging. Layer 2-owned; does not import Layer 1 internals."""

from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode


class S3ArtifactStaging:
    def __init__(self, *, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket
        self._keys: dict[UUID, str] = {}
        self._payloads: dict[UUID, bytes] = {}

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
        del kind
        checksum = sha256(payload).hexdigest()
        key = (
            f"layer2/structured/{tenant_id}/{run_id}/{step_id}/"
            f"{attempt_number}/{sequence}/{checksum}.ndjson"
        )
        artifact_id = uuid4()
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=payload,
                ContentType=content_type,
            )
        except Exception as error:
            raise Layer2Error(
                Layer2ErrorCode.L2_ARTIFACT_WRITE_FAILED,
                "Artifact store write failed",
                retryable=True,
            ) from error
        self._keys[artifact_id] = key
        self._payloads[artifact_id] = payload
        return {
            "artifact_id": artifact_id,
            "tenant_id": tenant_id,
            "run_id": run_id,
            "kind": "EXTRACTED_BATCH",
            "uri": f"s3://{self._bucket}/{key}",
            "checksum_sha256": checksum,
            "size_bytes": len(payload),
            "content_type": content_type,
            "state": "WRITTEN",
        }

    def commit(self, *, tenant_id: str, run_id: UUID, artifact_id: UUID) -> None:
        del tenant_id, run_id, artifact_id

    def mark_orphan(self, *, tenant_id: str, run_id: UUID, artifact_id: UUID) -> None:
        del tenant_id, run_id
        key = self._keys.get(artifact_id)
        if key is None:
            return
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except Exception as error:
            raise Layer2Error(
                Layer2ErrorCode.L2_ARTIFACT_WRITE_FAILED,
                "Orphan artifact cleanup failed",
                retryable=True,
            ) from error
        self._keys.pop(artifact_id, None)
        self._payloads.pop(artifact_id, None)

    def read(self, *, artifact_id: UUID) -> bytes:
        payload = self._payloads.get(artifact_id)
        if payload is None:
            raise Layer2Error(
                Layer2ErrorCode.L2_NORMALIZATION_FAILED,
                "Extracted artifact payload is missing",
            )
        return payload
