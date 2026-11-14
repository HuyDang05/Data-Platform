"""MongoDB catalog and bounded identity-only discovery policy."""

from ..technical_metadata import TechnicalItem, TechnicalItemKind

PERMITTED = frozenset(
    {"VALIDATE_CONNECTION", "LIST_COLLECTIONS", "DESCRIBE_VALIDATOR", "SAMPLE_ID_TYPES"}
)


def permits(operation: str) -> bool:
    return operation in PERMITTED


def normalize(raw: dict[str, object]) -> TechnicalItem:
    database, name = str(raw["database"]), str(raw["name"])
    attributes = {"validator_status": raw.get("validator_status", "UNAVAILABLE")}
    return TechnicalItem(TechnicalItemKind.COLLECTION, f"{database}.{name}", database, attributes)
