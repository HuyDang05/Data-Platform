"""Google Drive file-metadata-only policy."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset({"VALIDATE_CONNECTION", "LIST_FILES", "GET_FILE_METADATA"})


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    file_id, name = str(raw["file_id"]), str(raw["name"])
    attributes = {field: raw.get(field) for field in ("mime_type", "modified_at", "object_size")}
    return TechnicalItem(TechnicalItemKind.FILE, f"drive:{file_id}:{name}", None, attributes)
