"""S3-compatible object-metadata-only policy."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset({"VALIDATE_CONNECTION", "LIST_OBJECTS", "HEAD_OBJECT"})


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    bucket, key = str(raw["bucket"]), str(raw["key"])
    attributes = {
        name: raw.get(name) for name in ("object_size", "etag", "version_id", "modified_at")
    }
    return TechnicalItem(TechnicalItemKind.OBJECT, f"{bucket}/{key}", bucket, attributes)
