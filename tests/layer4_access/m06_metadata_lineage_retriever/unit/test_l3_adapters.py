from __future__ import annotations

from data_platform.layer4_access.m06_metadata_lineage_retriever.application.ports import (
    CatalogPortOutcome,
    LineagePortOutcome,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure import (
    L3CatalogAdapter,
    L3HeadAdapter,
    L3LineageAdapter,
)


def test_missing_public_operations_fail_closed_without_call() -> None:
    head = L3HeadAdapter()
    assert head.resolve_current(None, None, None).status == "NOT_READY"
    assert head.verify_pinned(None, None, None).safe_detail_code == "PINNED_AUTHORITY_NOT_READY"
    assert head.attest_receipt(None, None, None).status == "NOT_READY"
    assert head.revalidate(None, None, None).status == "NOT_READY"
    assert L3CatalogAdapter().read_catalog(None).status == "POLICY_FILTER_UNSUPPORTED"  # type: ignore[arg-type]
    lineage = L3LineageAdapter()
    assert lineage.resolve_reference(None).status == "STORE_UNAVAILABLE"  # type: ignore[arg-type]
    assert lineage.read_lineage(None).safe_detail_code == "LINEAGE_READER_NOT_READY"  # type: ignore[arg-type]


def test_dependency_exceptions_are_normalized_without_exception_text() -> None:
    def unavailable(_: object) -> object:
        raise ConnectionError("postgresql://secret@host/customer")

    catalog = L3CatalogAdapter(unavailable)  # type: ignore[arg-type]
    result = catalog.read_catalog(None)  # type: ignore[arg-type]
    assert result == CatalogPortOutcome("STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE")
    lineage = L3LineageAdapter(read=unavailable)  # type: ignore[arg-type]
    assert lineage.read_lineage(None) == LineagePortOutcome(
        "STORE_UNAVAILABLE", safe_detail_code="L3_M04_UNAVAILABLE"
    )  # type: ignore[arg-type]
    assert "secret" not in repr(result)


def test_adapter_invokes_only_explicitly_wired_operation() -> None:
    calls: list[object] = []
    adapter = L3CatalogAdapter(
        lambda request: calls.append(request) or CatalogPortOutcome("SUCCEEDED_COMPLETE")
    )
    assert adapter.read_catalog("request").status == "SUCCEEDED_COMPLETE"  # type: ignore[arg-type]
    assert calls == ["request"]
