"""Executable catalog adapters for the Wave A provider boundary.

Provider SDK clients are injected deliberately: credentials are resolved by the server and the
adapter only invokes reviewed catalog operations. MongoDB additionally samples at most 32 `_id`
values per collection to bind the manifest without exposing business fields or sampled values.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from bson.binary import Binary
from bson.int64 import Int64
from bson.objectid import ObjectId

from data_platform.layer1_integration.m02_connector_adapters.application.ports import (
    ValidationProviderFact,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.drive_traversal import (
    DriveFolderWorkV1,
    DriveTraversalCheckpointV1,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.errors import (
    AdapterFailure,
    ErrorCategory,
    ProviderMetadataError,
)
from data_platform.layer1_integration.m02_connector_adapters.domain.technical_metadata import (
    TechnicalItem,
    TechnicalItemKind,
    canonical_order,
)


class MongoMetadataClient(Protocol):
    def command(self, name: str) -> Mapping[str, Any]: ...
    def list_database_names(self) -> list[str]: ...
    def list_collections(self, database: str) -> list[Mapping[str, Any]]: ...
    def list_indexes(self, database: str, collection: str) -> list[Mapping[str, Any]]: ...
    def sample_ids(self, database: str, collection: str, limit: int = 32) -> list[object]: ...
    def close(self) -> None: ...


class S3MetadataClient(Protocol):
    def head_bucket(self, *, Bucket: str) -> Mapping[str, Any]: ...
    def list_objects_v2(self, **kwargs: Any) -> Mapping[str, Any]: ...


class DriveMetadataClient(Protocol):
    def get_file(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def list_files(self, **kwargs: Any) -> Mapping[str, Any]: ...
    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class DiscoveryPage:
    items: tuple[TechnicalItem, ...]
    next_cursor: str | None
    operations: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CheckpointDiscoveryPage:
    items: tuple[TechnicalItem, ...]
    checkpoint: DriveTraversalCheckpointV1
    operations: tuple[str, ...]


def _failure(provider: str, operation: str, error: Exception, attempt: int = 1) -> AdapterFailure:
    if isinstance(error, ProviderMetadataError):
        category = {
            "L1-CREDENTIAL-FAILED": ErrorCategory.AUTHENTICATION,
            "L1-PROVIDER-FORBIDDEN": ErrorCategory.AUTHORIZATION,
            "L1-SCOPE-NOT-FOUND": ErrorCategory.CONFIG,
            "L1-INVALID-SCOPE": ErrorCategory.CONFIG,
            "L1-PROVIDER-RATE-LIMIT": ErrorCategory.RATE_LIMIT,
            "L1-PROVIDER-QUOTA": ErrorCategory.RATE_LIMIT,
            "L1-PROVIDER-TIMEOUT": ErrorCategory.TIMEOUT,
            "L1-PROVIDER-UNAVAILABLE": ErrorCategory.NETWORK,
        }.get(error.code, ErrorCategory.INTERNAL)
        fingerprint = hashlib.sha256(f"{provider}:{error.code}:{error.status}".encode()).hexdigest()
        return AdapterFailure(
            error.code,
            category,
            "Provider metadata operation failed safely",
            operation,
            attempt,
            fingerprint,
            error.status,
        )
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
    """Uses catalog metadata plus a bounded identity-only sample for manifest binding."""

    def __init__(self, client: MongoMetadataClient, *, id_bson_type: str = "auto") -> None:
        self._client = client
        self._id_bson_type = id_bson_type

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
                    id_bson_type, id_bson_type_source = _observe_id_bson_type(
                        self._client, database, name, self._id_bson_type
                    )
                    if id_bson_type_source != "CONFIGURED_FALLBACK":
                        operations.append(f"sampleIds:{database}.{name}")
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
                                "id_bson_type": id_bson_type,
                                "id_bson_type_source": id_bson_type_source,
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


def _observe_id_bson_type(
    client: MongoMetadataClient, database: str, collection: str, fallback: str
) -> tuple[str, str]:
    sampler = getattr(client, "sample_ids", None)
    if not callable(sampler):
        return fallback, "CONFIGURED_FALLBACK"
    sample = sampler(database, collection, limit=32)
    observed = {_bson_id_type(value) for value in sample}
    observed.discard(None)
    if not sample:
        return fallback, "EMPTY_COLLECTION"
    if len(observed) == 1:
        return str(next(iter(observed))), "OBSERVED_SAMPLE"
    return "auto", "MIXED_SAMPLE"


def _bson_id_type(value: object) -> str | None:
    if isinstance(value, ObjectId):
        return "objectId"
    if isinstance(value, str):
        return "string"
    if isinstance(value, Int64):
        return "long"
    if isinstance(value, int) and not isinstance(value, bool):
        return "int"
    if isinstance(value, Binary) and value.subtype == 4:
        return "uuid"
    return None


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
        "nextPageToken,files(id,name,mimeType,size,createdTime,modifiedTime,md5Checksum,"
        "version,parents,driveId,trashed,shortcutDetails,capabilities(canDownload))"
    )
    ROOT_FIELDS = "id,name,mimeType,parents,driveId,trashed,capabilities(canDownload)"
    FOLDER_MIME = "application/vnd.google-apps.folder"
    SHORTCUT_MIME = "application/vnd.google-apps.shortcut"

    def __init__(
        self,
        client: DriveMetadataClient,
        root_folder_ids: tuple[str, ...] | str = ("root",),
        *,
        shared_drive_id: str | None = None,
        recursive: bool = True,
        include_mime_types: tuple[str, ...] = (),
        include_shortcuts: bool = False,
        max_depth: int = 20,
    ) -> None:
        roots = (root_folder_ids,) if isinstance(root_folder_ids, str) else root_folder_ids
        if not roots or max_depth < 1:
            raise ValueError("Google Drive traversal scope is invalid")
        self._client = client
        self._root_folder_ids = tuple(dict.fromkeys(roots))
        self._shared_drive_id = shared_drive_id
        self._recursive = recursive
        self._include_mime_types = frozenset(include_mime_types)
        self._include_shortcuts = include_shortcuts
        self._max_depth = max_depth

    def validate(self) -> tuple[tuple[ValidationProviderFact, ...], AdapterFailure | None]:
        try:
            facts: list[ValidationProviderFact] = []
            for root_id in self._root_folder_ids:
                item = self._client.get_file(
                    fileId=root_id,
                    fields=self.ROOT_FIELDS,
                    supportsAllDrives=True,
                )
                if item.get("mimeType") != self.FOLDER_MIME:
                    return (), _failure(
                        "google-drive",
                        "VALIDATE_CONNECTION",
                        ProviderMetadataError(400, "L1-INVALID-SCOPE"),
                    )
                if item.get("trashed") is True:
                    return (), _failure(
                        "google-drive",
                        "VALIDATE_CONNECTION",
                        ProviderMetadataError(404, "L1-SCOPE-NOT-FOUND"),
                    )
                drive_id = str(item.get("driveId") or "")
                if self._shared_drive_id and drive_id != self._shared_drive_id:
                    return (), _failure(
                        "google-drive",
                        "VALIDATE_CONNECTION",
                        ProviderMetadataError(400, "L1-INVALID-SCOPE"),
                    )
                facts.append(ValidationProviderFact(f"root:{root_id}", "AVAILABLE"))
            return tuple(facts), None
        except Exception as error:
            return (), _failure("google-drive", "VALIDATE_CONNECTION", error)

    def discover(self, cursor: str | None = None, page_size: int = 100) -> DiscoveryPage:
        """Compatibility page reader for one root; durable workers use checkpoint discovery."""
        try:
            checkpoint = self.initial_checkpoint()
            checkpoint = DriveTraversalCheckpointV1(
                checkpoint.current_folder,
                cursor,
                checkpoint.pending_folders,
                checkpoint.visited_folder_ids,
                checkpoint.seen_item_keys,
            )
            page = self.discover_checkpoint(checkpoint, page_size=page_size)
            return DiscoveryPage(
                page.items,
                page.checkpoint.current_page_token,
                page.operations,
            )
        except Exception as error:
            raise RuntimeError(_failure("google-drive", "DISCOVER_STRUCTURE", error).code) from None

    def initial_checkpoint(self) -> DriveTraversalCheckpointV1:
        queue = tuple(DriveFolderWorkV1(root, root, 0) for root in self._root_folder_ids)
        first, pending = queue[0], queue[1:]
        return DriveTraversalCheckpointV1(first, None, pending, (), ())

    def discover_checkpoint(
        self, checkpoint: DriveTraversalCheckpointV1, *, page_size: int = 100
    ) -> CheckpointDiscoveryPage:
        current, pending, visited = self._select_current(checkpoint)
        if current is None:
            completed = DriveTraversalCheckpointV1(
                current_folder=None,
                current_page_token=None,
                pending_folders=(),
                visited_folder_ids=tuple(sorted(visited)),
                seen_item_keys=checkpoint.seen_item_keys,
                processed_pages=checkpoint.processed_pages,
                processed_items=checkpoint.processed_items,
                processed_bytes=checkpoint.processed_bytes,
                excluded_trashed_items=checkpoint.excluded_trashed_items,
            )
            return CheckpointDiscoveryPage((), completed, ())
        request: dict[str, Any] = {
            "q": f"trashed = false and '{current.folder_id}' in parents",
            "pageSize": min(page_size, 1000),
            "fields": self.FIELDS,
            "supportsAllDrives": True,
            "includeItemsFromAllDrives": True,
        }
        if checkpoint.current_page_token:
            request["pageToken"] = checkpoint.current_page_token
        if self._shared_drive_id:
            request.update({"corpora": "drive", "driveId": self._shared_drive_id})
        response = self._client.list_files(**request)
        seen = set(checkpoint.seen_item_keys)
        items: list[TechnicalItem] = []
        next_pending = list(pending)
        page_bytes = 0
        trashed_items = 0
        drive_name = self._shared_drive_id or "my-drive"
        for raw in response.get("files", []):
            if not isinstance(raw, Mapping):
                continue
            if raw.get("trashed") is True:
                trashed_items += 1
                continue
            file_id = str(raw.get("id") or "")
            if not file_id:
                continue
            drive_id = str(raw.get("driveId") or drive_name)
            item_key = f"{drive_id}:{file_id}"
            if item_key in seen:
                continue
            seen.add(item_key)
            mime = str(raw.get("mimeType") or "")
            is_folder = mime == self.FOLDER_MIME
            is_shortcut = mime == self.SHORTCUT_MIME
            child_path = f"{current.path}/{raw.get('name') or file_id!s}"
            if (
                is_folder
                and self._recursive
                and current.depth < self._max_depth
                and file_id not in visited
            ):
                next_pending.append(DriveFolderWorkV1(file_id, child_path, current.depth + 1))
            include = (
                is_folder
                or (is_shortcut and self._include_shortcuts)
                or (
                    not is_shortcut
                    and (not self._include_mime_types or mime in self._include_mime_types)
                )
            )
            if not include:
                continue
            item = self._technical_item(raw, current, drive_id, child_path)
            items.append(item)
            page_bytes += len(json.dumps(item.attributes, sort_keys=True, default=str).encode())

        next_token = str(response["nextPageToken"]) if response.get("nextPageToken") else None
        if next_token:
            next_current = current
        elif next_pending:
            next_current, next_pending = next_pending[0], next_pending[1:]
        else:
            next_current = None
        updated = DriveTraversalCheckpointV1(
            current_folder=next_current,
            current_page_token=next_token,
            pending_folders=tuple(next_pending),
            visited_folder_ids=tuple(sorted(visited | {current.folder_id})),
            seen_item_keys=tuple(sorted(seen)),
            processed_pages=checkpoint.processed_pages + 1,
            processed_items=checkpoint.processed_items + len(items),
            processed_bytes=checkpoint.processed_bytes + page_bytes,
            excluded_trashed_items=checkpoint.excluded_trashed_items + trashed_items,
        )
        return CheckpointDiscoveryPage(canonical_order(items), updated, ("files.list",))

    @staticmethod
    def _select_current(
        checkpoint: DriveTraversalCheckpointV1,
    ) -> tuple[DriveFolderWorkV1 | None, tuple[DriveFolderWorkV1, ...], set[str]]:
        current = checkpoint.current_folder
        pending = checkpoint.pending_folders
        visited = set(checkpoint.visited_folder_ids)
        while (
            current is not None
            and current.folder_id in visited
            and not checkpoint.current_page_token
        ):
            if not pending:
                return None, (), visited
            current, pending = pending[0], pending[1:]
        return current, pending, visited

    def _technical_item(
        self,
        raw: Mapping[str, Any],
        parent: DriveFolderWorkV1,
        drive_id: str,
        display_path: str,
    ) -> TechnicalItem:
        file_id = str(raw["id"])
        mime = str(raw.get("mimeType") or "")
        container = drive_id or "my-drive"
        return TechnicalItem(
            TechnicalItemKind.FOLDER if mime == self.FOLDER_MIME else TechnicalItemKind.FILE,
            f"gdrive://{container}/{file_id}",
            f"gdrive://{container}/{parent.folder_id}",
            {
                "file_id": file_id,
                "path": display_path,
                "name": raw.get("name"),
                "mime_type": mime,
                "size": int(raw["size"]) if raw.get("size") else None,
                "modified_at": raw.get("modifiedTime"),
                "created_at": raw.get("createdTime"),
                "checksum": raw.get("md5Checksum"),
                "version_id": raw.get("version"),
                "drive_id": drive_id,
                "root_folder_id": self._root_folder_ids[0],
                "trashed": raw.get("trashed", False),
                "shortcut_details": raw.get("shortcutDetails"),
                "capabilities": raw.get("capabilities"),
            },
        )

    def close(self) -> None:
        close = getattr(self._client, "close", None)
        if callable(close):
            close()
