"""Capability-gated head/receipt authority adapter."""

from collections.abc import Callable
from typing import Any

from ..application.ports import AuthorityPortOutcome


class L3HeadAdapter:
    def __init__(
        self,
        *,
        current: Callable[[Any], AuthorityPortOutcome] | None = None,
        pinned: Callable[[Any], AuthorityPortOutcome] | None = None,
        receipt: Callable[[Any], AuthorityPortOutcome] | None = None,
        revalidate: Callable[[Any], AuthorityPortOutcome] | None = None,
    ) -> None:
        self._current, self._pinned, self._receipt, self._revalidate = (
            current,
            pinned,
            receipt,
            revalidate,
        )

    @staticmethod
    def _call(
        operation: Callable[[Any], AuthorityPortOutcome] | None, value: Any, code: str
    ) -> AuthorityPortOutcome:
        if operation is None:
            return AuthorityPortOutcome("NOT_READY", safe_detail_code=code)
        try:
            return operation(value)
        except (ConnectionError, TimeoutError):
            return AuthorityPortOutcome("STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE")

    def resolve_current(self, context: Any, intent: Any, budget: Any) -> AuthorityPortOutcome:
        return self._call(self._current, (context, intent, budget), "CURRENT_AUTHORITY_NOT_READY")

    def verify_pinned(self, context: Any, intent: Any, budget: Any) -> AuthorityPortOutcome:
        return self._call(self._pinned, (context, intent, budget), "PINNED_AUTHORITY_NOT_READY")

    def attest_receipt(self, context: Any, binding: Any, budget: Any) -> AuthorityPortOutcome:
        return self._call(self._receipt, (context, binding, budget), "RECEIPT_AUTHORITY_NOT_READY")

    def revalidate(self, context: Any, binding: Any, budget: Any) -> AuthorityPortOutcome:
        return self._call(self._revalidate, (context, binding, budget), "REVALIDATION_NOT_READY")


__all__ = ["L3HeadAdapter"]
