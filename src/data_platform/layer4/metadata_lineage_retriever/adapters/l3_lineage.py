"""Capability-gated typed reference and lineage adapter."""

from collections.abc import Callable

from ..application.ports import LineagePortOutcome, LineagePortRequest


class L3LineageAdapter:
    def __init__(
        self,
        *,
        resolve: Callable[[LineagePortRequest], LineagePortOutcome] | None = None,
        read: Callable[[LineagePortRequest], LineagePortOutcome] | None = None,
    ) -> None:
        self._resolve, self._read = resolve, read

    @staticmethod
    def _call(
        operation: Callable[[LineagePortRequest], LineagePortOutcome] | None,
        request: LineagePortRequest,
        code: str,
    ) -> LineagePortOutcome:
        if operation is None:
            return LineagePortOutcome("STORE_UNAVAILABLE", safe_detail_code=code)
        try:
            return operation(request)
        except (ConnectionError, TimeoutError):
            return LineagePortOutcome("STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE")

    def resolve_reference(self, request: LineagePortRequest) -> LineagePortOutcome:
        return self._call(self._resolve, request, "TYPED_REFERENCE_RESOLVER_NOT_READY")

    def read_lineage(self, request: LineagePortRequest) -> LineagePortOutcome:
        return self._call(self._read, request, "LINEAGE_READER_NOT_READY")


__all__ = ["L3LineageAdapter"]
