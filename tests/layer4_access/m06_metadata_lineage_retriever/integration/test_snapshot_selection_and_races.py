from __future__ import annotations

from data_platform.layer4_access.m06_metadata_lineage_retriever.application.ports import (
    AuthorityPortOutcome,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.application.revalidate_snapshot import (
    RevalidateSnapshot,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
    VerifiedSnapshotBinding,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.capabilities import (
    CapabilityProof,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
    AuthorizedContext,
    ExecutionBudget,
    VersionRef,
)

SHA = "a" * 64


def _binding(version: int = 1, selector: str = "PINNED_MANIFEST") -> VerifiedSnapshotBinding:
    return VerifiedSnapshotBinding(
        "binding",
        "org-a",
        "scope-a",
        selector,
        f"manifest-v{version}",
        version,
        SHA,
        f"receipt-v{version}",
        SHA,
        f"head-v{version}",
        {"L3-M01": version},
        "attestation",
    )


def _context() -> AuthorizedContext:
    return AuthorizedContext(
        "principal", "org-a", "audit", VersionRef("policy", 1, SHA), ("scope-a",)
    )


def _capability() -> CapabilityProof:
    return CapabilityProof(
        VersionRef("head", 2, SHA),
        "AVAILABLE",
        ("REVALIDATE",),
        ("PINNED_MANIFEST",),
        receipt_attestation="COMPLETE",
    )


class RevalidationPort:
    def __init__(self, outcome: AuthorityPortOutcome) -> None:
        self.outcome = outcome

    def revalidate(self, context: object, binding: object, budget: object) -> AuthorityPortOutcome:
        return self.outcome


def test_ac08_partial_manifest_binding_never_implies_omitted_artifact() -> None:
    binding = _binding(2)
    assert binding.manifest_id == "manifest-v2"
    assert "artifact-omitted" not in binding.store_projection_versions


def test_ac09_exact_pinned_version_is_retained_without_latest_fallback() -> None:
    binding = _binding(1)
    decision = RevalidateSnapshot(
        RevalidationPort(AuthorityPortOutcome("STILL_ELIGIBLE", binding))
    ).execute(_context(), binding, _capability(), ExecutionBudget(1000, 500))
    assert decision.status == "STILL_ELIGIBLE"
    assert decision.binding is binding


def test_ac10_v1_to_v2_change_retries_whole_request_and_revoke_closes() -> None:
    v1, v2 = _binding(1), _binding(2)
    changed = RevalidateSnapshot(
        RevalidationPort(AuthorityPortOutcome("STILL_ELIGIBLE", v2))
    ).execute(_context(), v1, _capability(), ExecutionBudget(1000, 500))
    revoked = RevalidateSnapshot(
        RevalidationPort(AuthorityPortOutcome("REVOKED", safe_detail_code="HEAD_REVOKED"))
    ).execute(_context(), v1, _capability(), ExecutionBudget(1000, 500))
    assert changed.status == "RETRY_WHOLE_REQUEST"
    assert changed.binding is None
    assert revoked.status == "REVOKED"
    assert revoked.binding is None
