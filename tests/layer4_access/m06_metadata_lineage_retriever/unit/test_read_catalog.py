from __future__ import annotations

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
    CatalogMetadataItem,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.references import (
    ExactReference,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    ExecutionBudget,
    VersionRef,
)

SHA = "d" * 64


def _context() -> AuthorizedContext:
    return AuthorizedContext(
        "principal", "org-a", "support", VersionRef("policy", 1, SHA), ("scope",)
    )


def _binding() -> VerifiedSnapshotBinding:
    return VerifiedSnapshotBinding(
        "binding",
        "org-a",
        "scope",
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


def _proofs() -> tuple[FilterProof, ...]:
    producer = VersionRef("producer", 1, SHA)
    return (
        FilterProof("ORGANIZATION", "SUPPORTED_PRE_READ", producer),
        FilterProof("SCOPE", "SUPPORTED_PRE_READ", producer),
    )


class Port:
    def __init__(self, outcome: CatalogPortOutcome) -> None:
        self.outcome = outcome
        self.calls = 0

    def read_catalog(self, request: object) -> CatalogPortOutcome:
        self.calls += 1
        return self.outcome


def test_unsupported_filter_fails_before_read() -> None:
    port = Port(CatalogPortOutcome("SUCCEEDED_COMPLETE"))
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA), "AVAILABLE", ("READ_CATALOG",), ("CURRENT",)
    )
    result = ReadAuthorizedCatalog(port).execute(
        _context(),
        _binding(),
        CatalogDirective(("ASSET",), ("name",), 10),
        capability,
        (),
        ExecutionBudget(1000, 500),
    )
    assert result.status == "POLICY_FILTER_UNSUPPORTED"
    assert port.calls == 0


def test_item_outside_binding_rejects_whole_page() -> None:
    ref = ExactReference("CATALOG_OBJECT", "object", 1, SHA)
    item = CatalogMetadataItem(
        ref,
        "org-a",
        "scope",
        ExactReference("ARTIFACT", "other-manifest", 1, SHA),
        ExactReference("ARTIFACT", "artifact", 1, SHA),
        "INTERNAL",
        "COMPLETE",
        {"name": "safe"},
    )
    port = Port(CatalogPortOutcome("SUCCEEDED_COMPLETE", (item,)))
    capability = CapabilityProof(
        VersionRef("producer", 1, SHA), "AVAILABLE", ("READ_CATALOG",), ("CURRENT",)
    )
    result = ReadAuthorizedCatalog(port).execute(
        _context(),
        _binding(),
        CatalogDirective(("ASSET",), ("name",), 10),
        capability,
        _proofs(),
        ExecutionBudget(1000, 500),
    )
    assert result.status == "SNAPSHOT_MISMATCH"
