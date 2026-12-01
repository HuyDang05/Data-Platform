from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.domain.capabilities import (
    CapabilityDecision,
    CapabilityState,
    FilterDimension,
    FilterProof,
)


@pytest.mark.unit
def test_every_mandatory_dimension_requires_pre_limit_supported_proof() -> None:
    proofs = (
        FilterProof(FilterDimension.ORGANIZATION, CapabilityState.SUPPORTED, "PRE_LIMIT_PAGE"),
        FilterProof(FilterDimension.SCOPE, CapabilityState.SUPPORTED, "PRE_LIMIT_PAGE"),
    )
    assert CapabilityDecision.evaluate(
        mandatory=(FilterDimension.ORGANIZATION, FilterDimension.SCOPE),
        proofs=proofs,
        query_kind="GET_ENTITY",
        query_families=("GET_ENTITY",),
        selector_mode="CURRENT",
        selector_modes=("CURRENT",),
    ).supported


@pytest.mark.unit
def test_unproven_or_post_limit_filter_blocks_and_limit_narrows() -> None:
    decision = CapabilityDecision.evaluate(
        mandatory=(FilterDimension.FIELD,),
        proofs=(FilterProof(FilterDimension.FIELD, CapabilityState.UNPROVEN, "NONE"),),
        query_kind="LIST_RECORDS",
        query_families=("LIST_RECORDS",),
        selector_mode="CURRENT",
        selector_modes=("CURRENT",),
    )
    assert not decision.supported and decision.blocking_dimensions == (FilterDimension.FIELD,)
    assert CapabilityDecision.effective_limit(100, 20, 7) == 7


@pytest.mark.unit
def test_supported_status_cannot_claim_no_enforcement() -> None:
    with pytest.raises(ValueError):
        FilterProof(FilterDimension.ROW, CapabilityState.SUPPORTED, "NONE")
