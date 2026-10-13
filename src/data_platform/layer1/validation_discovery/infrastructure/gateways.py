"""Adapters over public M01/M02 façades only."""

from __future__ import annotations

from typing import Any


class PublicFacadeGateway:
    def __init__(self, facade: object) -> None:
        self._facade = facade

    def invoke(self, operation: str, **values: object) -> Any:
        target = getattr(self._facade, operation, None)
        if not callable(target):
            raise LookupError(f"public façade operation unavailable: {operation}")
        return target(**values)
