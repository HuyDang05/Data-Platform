from tests.layer4.semantic_retriever_support import make_request

from data_platform.layer4.semantic_retriever.adapters.m02_plan import to_execution_context
from data_platform.layer4.semantic_retriever.adapters.m08_context import (
    narrow_effective_filter,
    require_pre_rank_proof,
)
from data_platform.layer4.semantic_retriever.domain.bindings import EffectiveFilter
from data_platform.layer4.semantic_retriever.domain.values import Classification


def test_hybrid_aggregate_preserves_m02_mode_branches_and_budget() -> None:
    context, capabilities = to_execution_context(make_request("HYBRID"))
    assert context.selected_mode == "HYBRID"
    assert [item.modality.value for item in context.branches] == ["LEXICAL", "DENSE"]
    assert set(capabilities) == {"LEXICAL", "DENSE"}
    assert context.budget.candidate_depth == 50


def test_m08_filter_narrowing_never_widens() -> None:
    planned = EffectiveFilter(asset_ids=("a", "b"), classifications=(Classification.INTERNAL,))
    permitted = EffectiveFilter(asset_ids=("b", "c"), classifications=(Classification.INTERNAL,))
    narrowed = narrow_effective_filter(planned, permitted)
    assert narrowed.asset_ids == ("b",)
    assert "c" not in narrowed.asset_ids


def test_lossy_obligation_proof_is_not_supported() -> None:
    context, _ = to_execution_context(make_request(proof_state="UNPROVEN"))
    decision = require_pre_rank_proof(context.filter_proofs)
    assert not decision.supported
    assert decision.blocking_dimensions
