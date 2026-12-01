"""Application-only runtime facade for M07."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any


class M07ServiceV1:
    def __init__(self, **handlers: Callable[[Any], Any]) -> None:
        self._handlers = handlers

    def _call(self, name: str, payload: Any) -> Any:
        handler = self._handlers.get(name)
        if handler is None:
            raise RuntimeError(f"M07 operation not composed: {name}")
        return handler(payload)

    def plan(self, payload: Any) -> Any:
        return self._call("plan", payload)

    def build(self, payload: Any) -> Any:
        return self._call("build", payload)

    def embed(self, payload: Any) -> Any:
        return self._call("embed", payload)

    def recover(self, payload: Any) -> Any:
        return self._call("recover", payload)

    def seal(self, payload: Any) -> Any:
        return self._call("seal", payload)

    def apply_review(self, payload: Any) -> Any:
        return self._call("apply_review", payload)


__all__ = ["M07ServiceV1"]
