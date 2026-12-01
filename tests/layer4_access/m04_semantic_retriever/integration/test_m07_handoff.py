from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.values import Modality
from tests.layer4_access.support.semantic_retriever_support import (
    FakePreparation,
    FakeSearch,
    make_request,
)


def test_m07_handoff_preserves_one_fused_pointer_without_assertion_confidence() -> None:
    result = build_semantic_retriever(
        {Modality.LEXICAL: FakePreparation(), Modality.DENSE: FakePreparation()},
        FakeSearch(),
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        lexical_preparation_accepted=True,
        dense_preparation_accepted=True,
        l3_m02_contract_accepted=True,
        l3_m04_binding_accepted=True,
    ).retrieve(make_request("HYBRID"))
    assert len(result.candidates) == 1
    candidate = result.candidates[0]
    assert candidate.fusion_owner == "L4_M04_RRF_V1"
    assert candidate.citation.evidence_reference_ids == ("evidence-001",)
    dumped = candidate.model_dump(mode="json")
    assert "assertion_confidence" not in dumped
    assert "fact_confidence" not in dumped
