"""REST/OpenAPI descriptor-only policy; no business response retrieval."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset({"VALIDATE_DESCRIPTOR", "LIST_OPERATIONS", "DESCRIBE_SCHEMA"})


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    method, path = str(raw["http_method"]).upper(), str(raw["path_template"])
    attributes = {
        field: raw.get(field)
        for field in ("http_method", "path_template", "operation_id", "schema_ref")
    }
    return TechnicalItem(TechnicalItemKind.API_OPERATION, f"{method} {path}", None, attributes)
