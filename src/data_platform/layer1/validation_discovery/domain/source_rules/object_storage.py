"""S3-compatible and Google Drive structural metadata rules."""

from typing import Any

KINDS = frozenset({"OBJECT", "FILE"})
ALLOWED = frozenset({"size", "version_id", "etag", "checksum", "mime_type", "modified_at"})


def canonicalize(kind: str, identity: str, attributes: dict[str, Any]) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unsupported object-storage kind: {kind}")
    if any(key in attributes for key in ("body", "content", "bytes", "download_url")):
        raise ValueError("object/file content reads are forbidden")
    if not any(attributes.get(key) for key in ("version_id", "checksum", "etag", "modified_at")):
        raise ValueError("a stable version/checksum fallback is required")
    selected = {key: attributes[key] for key in sorted(ALLOWED) if key in attributes}
    return {"kind": kind, "identity": identity, "attributes": selected}
