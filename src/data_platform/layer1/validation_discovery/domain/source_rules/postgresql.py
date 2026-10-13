"""PostgreSQL metadata-only canonical rules."""

from typing import Any

KINDS = frozenset({"RELATION", "COLUMN", "CONSTRAINT", "INDEX"})
ALLOWED = {
    "RELATION": frozenset({"relation_kind", "comment_hash"}),
    "COLUMN": frozenset({"native_type", "nullable", "default_expression"}),
    "CONSTRAINT": frozenset({"constraint_kind", "column_identities"}),
    "INDEX": frozenset({"unique", "index_kind", "column_identities"}),
}


def canonicalize(kind: str, identity: str, attributes: dict[str, Any]) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unsupported PostgreSQL kind: {kind}")
    if identity.count(".") < 1:
        raise ValueError("PostgreSQL identity must include schema and object")
    return {"kind": kind, "identity": identity, "attributes": _select(kind, attributes)}


def _select(kind: str, values: dict[str, Any]) -> dict[str, Any]:
    return {key: values[key] for key in sorted(ALLOWED[kind]) if key in values}
