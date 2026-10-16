"""Executable metadata-only adapters for the Wave A provider boundary.

Provider SDK clients are injected deliberately: credentials are resolved by the server and the
adapter only invokes the reviewed metadata operations listed by each protocol.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from ..application.ports import ValidationProviderFact
from ..domain.errors import AdapterFailure, ErrorCategory
from ..domain.technical_metadata import TechnicalItem, TechnicalItemKind, canonical_order


class MongoMetadataClient(Protocol):
    def command(self, name: str) -> Mapping[str, Any]: ...
    def list_database_names(self) -> list[str]: ...
    def list_collections(self, database: str) -> list[Mapping[str, Any]]: ...
    def list_indexes(self, database: str, collection: str) -> list[Mapping[str, Any]]: ...
    def close(self) -> None: ...


class S3MetadataClient(Protocol):
    def head_bucket(self, *, Bucket: str) -> Mapping[str, Any]: ...
    def list_objects_v2(self, **kwargs: Any) -> Mapping[str, Any]: ...


class DriveMetadataClient(Protocol):
    def list_files(self, **kwargs: Any) -> Mapping[str, Any]: ...


@dataclass(frozen=True, slots=True)
class DiscoveryPage:
    items: tuple[TechnicalItem, ...]
    next_cursor: str | None
    operations: tuple[str, ...]


def _failure(provider: str, operation: str, error: Exception, attempt: int = 1) -> AdapterFailure:
    text = str(error).lower()
    category, code, message = (
        ErrorCategory.INTERNAL,
        "L1-PROVIDER-FAILED",
        "Provider metadata operation failed",
    )
    if isinstance(error, (TimeoutError, ConnectionError)):
        category, code, message = (
            ErrorCategory.TIMEOUT,
            "L1-PROVIDER-TIMEOUT",
            "Provider metadata operation timed out",
        )
    elif "credential" in text or "auth" in text or "token" in text:
        category, code, message = (
            ErrorCategory.AUTHENTICATION,
            "L1-CREDENTIAL-FAILED",
            "Credential reference could not authenticate",
        )
    elif "rate" in text or "429" in text:
        category, code, message = (
            ErrorCategory.RATE_LIMIT,
            "L1-PROVIDER-RATE-LIMIT",
            "Provider rate limit was reached",
        )
    fingerprint = hashlib.sha256(f"{provider}:{type(error).__qualname__}".encode()).hexdigest()
    return AdapterFailure(code, category, message, operation, attempt, fingerprint)


class MongoDBMetadataAdapter:
    """Uses ping/hello and catalog metadata; never calls find, aggregate or sample."""

    def __init__(self, client: MongoMetadataClient) -> None:
        self._client = client

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            self._client.command("ping")
            self._client.command("hello")
            return (ValidationProviderFact("connection", "AVAILABLE"),), None
        except Exception as error:
            return (), _failure("mongodb", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        try:
            values: list[TechnicalItem] = []
            operations = ["listDatabaseNames"]
            for database in self._client.list_database_names():
                operations.append(f"listCollections:{database}")
                for raw in self._client.list_collections(database):
                    name = str(raw["name"])
                    validator = (
                        raw.get("options", {}).get("validator")
                        if isinstance(raw.get("options"), Mapping)
                        else None
                    )
                    values.append(
                        TechnicalItem(
                            TechnicalItemKind.COLLECTION,
                            f"{database}.{name}",
                            database,
                            {
                                "database": database,
                                "collection": name,
                                "observed_schema": validator
                                if isinstance(validator, Mapping)
                                else None,
                                "observation_level": "DECLARED_VALIDATOR"
                                if validator
                                else "UNAVAILABLE",
                                "document_count_estimate": raw.get("estimatedDocumentCount"),
                            },
                        )
                    )
                    operations.append(f"listIndexes:{database}.{name}")
                    for index in self._client.list_indexes(database, name):
                        values.append(
                            TechnicalItem(
                                TechnicalItemKind.INDEX,
                                f"{database}.{name}.{index.get('name', 'index')}",
                                f"{database}.{name}",
                                {"keys": index.get("key")},
                            )
                        )
            ordered = canonical_order(values)
            offset = int(cursor or "0")
            page = ordered[offset : offset + page_size]
            next_cursor = str(offset + page_size) if offset + page_size < len(ordered) else None
            return DiscoveryPage(page, next_cursor, tuple(operations))
        except Exception as error:
            raise RuntimeError(_failure("mongodb", "DISCOVER_STRUCTURE", error).code) from None

    def close(self) -> None:
        self._client.close()


class S3MetadataAdapter:
    """Uses HeadBucket and ListObjectsV2 only; GetObject is not part of the port."""

    def __init__(self, client: S3MetadataClient, bucket: str, prefix: str = "") -> None:
        self._client, self._bucket, self._prefix = client, bucket, prefix

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            self._client.head_bucket(Bucket=self._bucket)
            self._client.list_objects_v2(Bucket=self._bucket, Prefix=self._prefix, MaxKeys=1)
            return (ValidationProviderFact("metadata_access", "AVAILABLE"),), None
        except Exception as error:
            return (), _failure("s3-compatible", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        try:
            request: dict[str, Any] = {
                "Bucket": self._bucket,
                "Prefix": self._prefix,
                "MaxKeys": min(page_size, 1000),
            }
            if cursor:
                request["ContinuationToken"] = cursor
            response = self._client.list_objects_v2(**request)
            items = [
                TechnicalItem(
                    TechnicalItemKind.FILE,
                    f"s3://{self._bucket}/{obj['Key']}",
                    f"s3://{self._bucket}/{self._prefix}",
                    {
                        "container": self._bucket,
                        "path": obj["Key"],
                        "size": obj.get("Size"),
                        "modified_at": obj.get("LastModified"),
                        "etag": obj.get("ETag"),
                        "version_id": obj.get("VersionId"),
                        "mime_type": obj.get("ContentType"),
                    },
                )
                for obj in response.get("Contents", [])
            ]
            return DiscoveryPage(
                canonical_order(items),
                response.get("NextContinuationToken"),
                ("HeadBucket", "ListObjectsV2"),
            )
        except Exception as error:
            raise RuntimeError(
                _failure("s3-compatible", "DISCOVER_STRUCTURE", error).code
            ) from None

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            close()


class GoogleDriveMetadataAdapter:
    """Uses files.list metadata only; no media, export, thumbnail or content methods exist."""

    FIELDS = (
        "nextPageToken,files(id,name,mimeType,size,modifiedTime,md5Checksum,"
        "version,parents,driveId)"
    )

    def __init__(self, client: DriveMetadataClient, folder_id: str = "root") -> None:
        self._client, self._folder_id = client, folder_id

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            self._client.list_files(
                q=f"'{self._folder_id}' in parents", pageSize=1, fields=self.FIELDS
            )
            return (ValidationProviderFact("metadata_access", "AVAILABLE"),), None
        except Exception as error:
            return (), _failure("google-drive", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        try:
            response = self._client.list_files(
                q=f"'{self._folder_id}' in parents",
                pageSize=min(page_size, 1000),
                pageToken=cursor,
                fields=self.FIELDS,
            )
            items = [
                TechnicalItem(
                    TechnicalItemKind.FILE,
                    f"gdrive://{item['id']}",
                    f"gdrive://{self._folder_id}",
                    {
                        "file_id": item["id"],
                        "path": item.get("name"),
                        "mime_type": item.get("mimeType"),
                        "size": int(item["size"]) if item.get("size") else None,
                        "modified_at": item.get("modifiedTime"),
                        "checksum": item.get("md5Checksum"),
                        "version_id": item.get("version"),
                        "drive_id": item.get("driveId"),
                    },
                )
                for item in response.get("files", [])
            ]
            return DiscoveryPage(
                canonical_order(items), response.get("nextPageToken"), ("files.list",)
            )
        except Exception as error:
            raise RuntimeError(_failure("google-drive", "DISCOVER_STRUCTURE", error).code) from None

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            close()
