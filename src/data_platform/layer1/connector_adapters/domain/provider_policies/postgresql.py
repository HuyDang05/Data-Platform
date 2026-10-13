"""PostgreSQL catalog-only business policy."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset({"VALIDATE_CONNECTION", "DISCOVER_CATALOG", "DESCRIBE_RELATION"})


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    schema = str(raw.get("schema") or "public")
    name = str(raw["name"])
    kind = TechnicalItemKind(str(raw.get("kind") or "RELATION"))
    return TechnicalItem(
        kind,
        f"{schema}.{name}",
        schema,
        {key: value for key, value in raw.items() if key not in {"schema", "name", "kind"}},
    )
