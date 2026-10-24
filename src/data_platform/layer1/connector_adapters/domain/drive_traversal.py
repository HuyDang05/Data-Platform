"""Credential-free Google Drive BFS checkpoint values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class DriveFolderWorkV1:
    folder_id: str
    path: str
    depth: int

    def __post_init__(self) -> None:
        if not self.folder_id.strip() or self.depth < 0:
            raise ValueError("invalid Drive folder work item")

    def to_dict(self) -> dict[str, Any]:
        return {"folder_id": self.folder_id, "path": self.path, "depth": self.depth}

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> DriveFolderWorkV1:
        return cls(str(value["folder_id"]), str(value.get("path") or ""), int(value["depth"]))


@dataclass(frozen=True, slots=True)
class DriveTraversalCheckpointV1:
    """Serializable traversal state; credential material is intentionally unrepresentable."""

    current_folder: DriveFolderWorkV1 | None
    current_page_token: str | None
    pending_folders: tuple[DriveFolderWorkV1, ...]
    visited_folder_ids: tuple[str, ...]
    seen_item_keys: tuple[str, ...]
    processed_pages: int = 0
    processed_items: int = 0
    processed_bytes: int = 0
    excluded_trashed_items: int = 0
    schema_version: str = "1.0"

    def __post_init__(self) -> None:
        if self.schema_version != "1.0":
            raise ValueError("unsupported Drive traversal checkpoint")
        if (
            min(
                self.processed_pages,
                self.processed_items,
                self.processed_bytes,
                self.excluded_trashed_items,
            )
            < 0
        ):
            raise ValueError("Drive traversal counters must be non-negative")
        if len(set(self.visited_folder_ids)) != len(self.visited_folder_ids):
            raise ValueError("visited Drive folders must be unique")
        if len(set(self.seen_item_keys)) != len(self.seen_item_keys):
            raise ValueError("seen Drive items must be unique")

    @property
    def depth(self) -> int:
        return self.current_folder.depth if self.current_folder is not None else 0

    @property
    def complete(self) -> bool:
        return self.current_folder is None and not self.pending_folders

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "current_folder": self.current_folder.to_dict() if self.current_folder else None,
            "current_page_token": self.current_page_token,
            "pending_folder_queue": [item.to_dict() for item in self.pending_folders],
            "visited_folder_ids": list(self.visited_folder_ids),
            "seen_item_keys": list(self.seen_item_keys),
            "processed_pages": self.processed_pages,
            "processed_items": self.processed_items,
            "processed_bytes": self.processed_bytes,
            "excluded_trashed_items": self.excluded_trashed_items,
            "depth": self.depth,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> DriveTraversalCheckpointV1:
        forbidden = {"credential", "private_key", "service_account", "token"}
        pending: list[Any] = [value]
        unsafe = False
        while pending:
            candidate = pending.pop()
            if isinstance(candidate, dict):
                if forbidden & candidate.keys():
                    unsafe = True
                    break
                pending.extend(candidate.values())
            elif isinstance(candidate, list):
                pending.extend(candidate)
        if unsafe:
            raise ValueError("credential fields are forbidden in Drive checkpoints")
        current = value.get("current_folder")
        return cls(
            current_folder=DriveFolderWorkV1.from_dict(current)
            if isinstance(current, dict)
            else None,
            current_page_token=str(value["current_page_token"])
            if value.get("current_page_token")
            else None,
            pending_folders=tuple(
                DriveFolderWorkV1.from_dict(item)
                for item in value.get("pending_folder_queue", [])
                if isinstance(item, dict)
            ),
            visited_folder_ids=tuple(str(item) for item in value.get("visited_folder_ids", [])),
            seen_item_keys=tuple(str(item) for item in value.get("seen_item_keys", [])),
            processed_pages=int(value.get("processed_pages", 0)),
            processed_items=int(value.get("processed_items", 0)),
            processed_bytes=int(value.get("processed_bytes", 0)),
            excluded_trashed_items=int(value.get("excluded_trashed_items", 0)),
            schema_version=str(value.get("schema_version", "1.0")),
        )


__all__ = ["DriveFolderWorkV1", "DriveTraversalCheckpointV1"]
