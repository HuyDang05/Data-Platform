"""Pure provider policies; no SDK or network behavior is permitted here."""

from typing import Protocol

from ..technical_metadata import TechnicalItem

PROHIBITED_OPERATIONS = frozenset({"WRITE", "DELETE", "EXECUTE_BUSINESS_QUERY", "FETCH_PAYLOAD"})


class ProviderPolicy(Protocol):
    def permits(self, operation: str) -> bool: ...

    def normalize(self, raw: dict[str, object]) -> TechnicalItem: ...
