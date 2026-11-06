"""Public-only upstream reader ports."""

from __future__ import annotations

from typing import Any, Protocol


class NormalizedInputReader(Protocol):
    def read_page(self, request: Any) -> Any: ...
    def resolve_evidence(self, request: Any) -> Any: ...


class AcceptedSemanticReader(Protocol):
    def read_accepted_page(self, request: Any) -> Any: ...


__all__ = ["AcceptedSemanticReader", "NormalizedInputReader"]
