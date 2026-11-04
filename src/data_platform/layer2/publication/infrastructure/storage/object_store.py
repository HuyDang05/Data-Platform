"""Small provider-neutral object API plus an S3-compatible client adapter."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Protocol, cast


@dataclass(frozen=True, slots=True)
class ObjectMetadata:
    key: str
    size: int
    checksum: str


class ObjectStore(Protocol):
    def put(self, key: str, body: bytes, metadata: dict[str, str]) -> None: ...
    def get(self, key: str) -> bytes: ...
    def head(self, key: str) -> ObjectMetadata | None: ...
    def delete(self, key: str) -> None: ...
    def list(self, prefix: str, limit: int) -> Iterable[ObjectMetadata]: ...


class S3Client(Protocol):
    def put_object(self, **kwargs: Any) -> Any: ...
    def get_object(self, **kwargs: Any) -> Any: ...
    def head_object(self, **kwargs: Any) -> Any: ...
    def delete_object(self, **kwargs: Any) -> Any: ...
    def list_objects_v2(self, **kwargs: Any) -> Any: ...


class S3CompatibleObjectStore:
    """Works with boto3/MinIO-compatible clients without leaking bucket keys to domain code."""

    def __init__(self, client: S3Client, bucket: str) -> None:
        self._client, self._bucket = client, bucket

    def put(self, key: str, body: bytes, metadata: dict[str, str]) -> None:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=body, Metadata=metadata)

    def get(self, key: str) -> bytes:
        result = self._client.get_object(Bucket=self._bucket, Key=key)
        return cast(bytes, result["Body"].read())

    def head(self, key: str) -> ObjectMetadata | None:
        try:
            result = self._client.head_object(Bucket=self._bucket, Key=key)
        except Exception as error:
            status = (
                getattr(error, "response", {}).get("ResponseMetadata", {}).get("HTTPStatusCode")
            )
            if status == 404:
                return None
            raise
        metadata = result.get("Metadata", {})
        return ObjectMetadata(key, int(result["ContentLength"]), str(metadata.get("sha256", "")))

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def list(self, prefix: str, limit: int) -> Iterable[ObjectMetadata]:
        result = self._client.list_objects_v2(Bucket=self._bucket, Prefix=prefix, MaxKeys=limit)
        return tuple(
            ObjectMetadata(item["Key"], int(item["Size"]), "")
            for item in result.get("Contents", ())
        )


__all__ = ["ObjectMetadata", "ObjectStore", "S3Client", "S3CompatibleObjectStore"]
