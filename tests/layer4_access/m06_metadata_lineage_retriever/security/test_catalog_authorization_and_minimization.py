from __future__ import annotations

import pytest

from data_platform.layer4_access.m06_metadata_lineage_retriever.application.ports import (
    CatalogPortOutcome,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.application.read_catalog import (
    ReadAuthorizedCatalog,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
    VerifiedSnapshotBinding,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.capabilities import (
    CapabilityProof,
    FilterProof,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.catalog import (
    CatalogDirective,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    ExecutionBudget,
    VersionRef,
)

SHA = "a" * 64


class CatalogPort:
    def __init__(self) -> None:
        self.calls = 0

    def read_catalog(self, request: object) -> CatalogPortOutcome:
        self.calls += 1
        return CatalogPortOutcome("NOT_FOUND")


def _binding() -> VerifiedSnapshotBinding:
    return VerifiedSnapshotBinding(
        "binding",
        "org-a",
        "scope-a",
        "CURRENT",
        "manifest",
        1,
        SHA,
        "receipt",
        SHA,
        "head",
        {"L3-M01": 1},
        "attestation",
    )


def _context(org: str = "org-a") -> AuthorizedContext:
    return AuthorizedContext(
        "principal",
        org,
        "catalog",
        VersionRef("policy", 1, SHA),
        ("scope-a",),
        {"ASSET": ("asset-1",)},
    )


def _capability() -> CapabilityProof:
    return CapabilityProof(
        VersionRef("catalog", 1, SHA), "AVAILABLE", ("READ_CATALOG",), ("CURRENT",)
    )


def test_ac11_wrong_tenant_and_unproven_filter_make_zero_calls() -> None:
    port = CatalogPort()
    service = ReadAuthorizedCatalog(port)
    directive = CatalogDirective(("ASSET",), ("name",), 10)
    denied = service.execute(
        _context("org-b"), _binding(), directive, _capability(), (), ExecutionBudget(1000, 500)
    )
    unsupported = service.execute(
        _context(), _binding(), directive, _capability(), (), ExecutionBudget(1000, 500)
    )
    assert denied.status == "DENIED"
    assert unsupported.status == "POLICY_FILTER_UNSUPPORTED"
    assert port.calls == 0
    assert "title" not in repr(denied).lower()
    assert "cursor" not in repr(denied).lower()


def test_ac12_catalog_projection_rejects_content_and_protected_locator() -> None:
    with pytest.raises(ValueError):
        CatalogDirective(("ASSET",), ("raw_pdf_text",), 10)
    with pytest.raises(ValueError):
        CatalogDirective(("SOURCE",), ("protected_locator",), 10)


def test_ac13_supported_filters_must_be_proven_before_read() -> None:
    producer = VersionRef("catalog", 1, SHA)
    proofs = (
        FilterProof("ORGANIZATION", "SUPPORTED_PRE_READ", producer),
        FilterProof("SCOPE", "SUPPORTED_PRE_READ", producer),
        FilterProof("ASSET", "UNSUPPORTED", producer),
    )
    port = CatalogPort()
    outcome = ReadAuthorizedCatalog(port).execute(
        _context(),
        _binding(),
        CatalogDirective(("ASSET",), ("name",), 10),
        _capability(),
        proofs,
        ExecutionBudget(1000, 500),
    )
    assert outcome.status == "POLICY_FILTER_UNSUPPORTED"
    assert port.calls == 0
