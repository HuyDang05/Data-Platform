from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.catalog import (
    CatalogDirective,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.references import (
    ExactReference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure import L3HeadAdapter
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import SafeErrorV1


def test_producer_exception_text_secret_and_pii_are_not_exposed() -> None:
    def explode(_: object) -> object:
        raise ConnectionError("postgresql://admin:secret@host customer@example.com")

    outcome = L3HeadAdapter(current=explode).resolve_current(None, None, None)  # type: ignore[arg-type]
    serialized = repr(outcome)
    assert outcome.status == "STORE_UNAVAILABLE"
    assert "secret" not in serialized
    assert "customer@example.com" not in serialized
    error = SafeErrorV1(
        code="L4-M06-STORE-UNAVAILABLE",
        retryability="RETRY_AFTER_DEPENDENCY_READY",
        owner_category="L3_M04",
    )
    assert set(error.model_dump()) <= {"code", "retryability", "owner_category", "safe_detail_code"}


def test_cursor_and_cache_style_context_reuse_are_rejected() -> None:
    with pytest.raises(ValueError, match="continuation"):
        CatalogDirective(("ASSET",), ("name",), 10, cursor="replay-from-other-principal")


@pytest.mark.parametrize("public_id", ["", " leading", "trailing ", "\n", "tenant-a\nsecret"])
def test_reference_identifiers_reject_empty_or_injection_shaped_values(public_id: str) -> None:
    with pytest.raises(ValueError):
        ExactReference("FACT", public_id, 1, "a" * 64)


def test_cross_tenant_errors_are_content_free_and_indistinguishable() -> None:
    first = L3HeadAdapter().resolve_current("org-a", None, None)
    second = L3HeadAdapter().resolve_current("org-b", None, None)
    assert first == second
    assert "org-a" not in repr(first) and "org-b" not in repr(second)
