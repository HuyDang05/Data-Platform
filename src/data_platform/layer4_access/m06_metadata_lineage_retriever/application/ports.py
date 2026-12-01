"""Public-contract-shaped ports for L4-M06."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..domain.bindings import CurrentIntent, PinnedIntent, VerifiedSnapshotBinding
from ..domain.catalog import CatalogDirective, CatalogMetadataItem
from ..domain.completeness import EvidenceChain
from ..domain.references import TypedReference
from ..domain.values import AuthorizedContext, ExecutionBudget


@dataclass(frozen=True, slots=True)
class AuthorityPortOutcome:
    status: str
    binding: VerifiedSnapshotBinding | None = None
    safe_detail_code: str | None = None


@dataclass(frozen=True, slots=True)
class CatalogPortRequest:
    context: AuthorizedContext
    binding: VerifiedSnapshotBinding
    directive: CatalogDirective
    budget: ExecutionBudget


@dataclass(frozen=True, slots=True)
class CatalogPortOutcome:
    status: str
    items: tuple[CatalogMetadataItem, ...] = ()
    safe_detail_code: str | None = None


@dataclass(frozen=True, slots=True)
class LineagePortRequest:
    context: AuthorizedContext
    binding: VerifiedSnapshotBinding
    reference: TypedReference
    claim_kind: str
    direction: str
    budget: ExecutionBudget


@dataclass(frozen=True, slots=True)
class LineagePortOutcome:
    status: str
    chains: tuple[EvidenceChain, ...] = ()
    safe_detail_code: str | None = None


class CurrentHeadAuthorityPort(Protocol):
    def resolve_current(
        self, context: AuthorizedContext, intent: CurrentIntent, budget: ExecutionBudget
    ) -> AuthorityPortOutcome: ...


class PinnedSnapshotAuthorityPort(Protocol):
    def verify_pinned(
        self, context: AuthorizedContext, intent: PinnedIntent, budget: ExecutionBudget
    ) -> AuthorityPortOutcome: ...


class ReceiptEligibilityPort(Protocol):
    def attest_receipt(
        self, context: AuthorizedContext, binding: VerifiedSnapshotBinding, budget: ExecutionBudget
    ) -> AuthorityPortOutcome: ...


class CatalogReadPort(Protocol):
    def read_catalog(self, request: CatalogPortRequest) -> CatalogPortOutcome: ...


class LineageReadPort(Protocol):
    def read_lineage(self, request: LineagePortRequest) -> LineagePortOutcome: ...


class TypedReferenceResolverPort(Protocol):
    def resolve_reference(self, request: LineagePortRequest) -> LineagePortOutcome: ...


class SnapshotRevalidationPort(Protocol):
    def revalidate(
        self, context: AuthorizedContext, binding: VerifiedSnapshotBinding, budget: ExecutionBudget
    ) -> AuthorityPortOutcome: ...


__all__ = [
    name
    for name in globals()
    if name.endswith("Port") or name.endswith("Request") or name.endswith("Outcome")
]
