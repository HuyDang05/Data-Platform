"""Lossless mapping for the server-owned M08 context and pre-traversal proofs."""

from __future__ import annotations

from ..domain.capabilities import FilterDimension, FilterProof, ProofState
from ..domain.values import Authorization, VersionRef
from ..public.v1 import AuthorizedGraphContextV1, FilterProofV1


def authorization_from_public(value: AuthorizedGraphContextV1) -> Authorization:
    return Authorization(
        value.principal_id,
        value.organization_id,
        value.roles,
        value.purpose_code,
        VersionRef(value.policy.id, value.policy.version, value.policy.checksum),
        value.permitted_scope_keys,
        value.obligation_codes,
    )


def proofs_from_public(values: tuple[FilterProofV1, ...]) -> tuple[FilterProof, ...]:
    return tuple(
        FilterProof(
            FilterDimension(item.dimension),
            ProofState(item.state),
            item.producer_contract_checksum,
            item.safe_detail_code,
        )
        for item in values
    )


__all__ = ["authorization_from_public", "proofs_from_public"]
