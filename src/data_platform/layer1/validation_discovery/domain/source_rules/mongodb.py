"""MongoDB canonical rules; business-field inference and sampled values are forbidden."""

from typing import Any

KINDS = frozenset({"COLLECTION", "VIEW", "INDEX"})
ALLOWED = frozenset(
    {
        "options_fingerprint",
        "validator_schema",
        "unique",
        "index_kind",
        "id_bson_type",
        "id_bson_type_source",
    }
)


def canonicalize(kind: str, identity: str, attributes: dict[str, Any]) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unsupported MongoDB kind: {kind}")
    if any(
        key in attributes
        for key in ("sample", "sampled_ids", "document", "documents", "inferred_schema")
    ):
        raise ValueError("sampled values and business-field inference are forbidden")
    selected = {key: attributes[key] for key in sorted(ALLOWED) if key in attributes}
    return {"kind": kind, "identity": identity, "attributes": selected}
