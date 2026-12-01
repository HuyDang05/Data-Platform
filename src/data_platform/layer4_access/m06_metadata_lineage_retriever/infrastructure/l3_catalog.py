"""Capability-gated producer-filtered catalog adapter."""

from collections.abc import Callable

from ..application.ports import CatalogPortOutcome, CatalogPortRequest


class L3CatalogAdapter:
    def __init__(
        self, read: Callable[[CatalogPortRequest], CatalogPortOutcome] | None = None
    ) -> None:
        self._read = read

    def read_catalog(self, request: CatalogPortRequest) -> CatalogPortOutcome:
        if self._read is None:
            return CatalogPortOutcome(
                "POLICY_FILTER_UNSUPPORTED", safe_detail_code="FILTERED_CATALOG_NOT_READY"
            )
        try:
            return self._read(request)
        except (ConnectionError, TimeoutError):
            return CatalogPortOutcome("STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE")


__all__ = ["L3CatalogAdapter"]
