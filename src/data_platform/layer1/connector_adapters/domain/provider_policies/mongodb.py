"""MongoDB metadata-only business policy."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset({"VALIDATE_CONNECTION", "LIST_COLLECTIONS", "DESCRIBE_VALIDATOR"})


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    database, name = str(raw["database"]), str(raw["name"])
    attributes = {"validator_status": raw.get("validator_status", "UNAVAILABLE")}
    return TechnicalItem(TechnicalItemKind.COLLECTION, f"{database}.{name}", database, attributes)
