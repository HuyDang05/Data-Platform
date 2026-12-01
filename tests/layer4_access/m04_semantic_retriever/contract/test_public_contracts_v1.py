import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m04_semantic_retriever.public.v1 import (
    BranchOutcomeV1,
    FusionProofV1,
    SafeErrorV1,
    SemanticCandidateV1,
    SemanticRetrievalResultV1,
)
from tests.layer4_access.support.semantic_retriever_support import (
    ARTIFACT,
    CITATION,
    MANIFEST,
    A,
    C,
    make_request,
)


def _candidate(**changes: object) -> SemanticCandidateV1:
    values: dict[str, object] = {
        "organization_id": "org-acme",
        "scope_key": "support",
        "manifest_id": "manifest-001",
        "manifest_version": 4,
        "manifest_checksum": MANIFEST,
        "profile_root": A,
        "chunk_id": "chunk-001",
        "chunk_version": 1,
        "artifact_id": "artifact-001",
        "artifact_version": 3,
        "artifact_checksum": ARTIFACT,
        "membership_state": "CURRENT",
        "classification": "INTERNAL",
        "citation": {
            "citation_map_id": "citation-001",
            "citation_map_version": 2,
            "citation_checksum": CITATION,
            "evidence_reference_ids": ["evidence-001"],
        },
        "lexical_rank": 1,
        "lexical_score": 9.5,
        "lexical_search_path": "EXACT",
        "fused_rank": 1,
        "fused_score": 1 / 61,
        "fusion_owner": "L4_M04_RRF_V1",
    }
    values.update(changes)
    return SemanticCandidateV1.model_validate(values)


def test_execution_modes_require_exact_branches() -> None:
    request = make_request("HYBRID")
    assert [item.modality for item in request.branches] == ["LEXICAL", "DENSE"]
    value = request.model_dump(mode="json")
    value["branches"] = value["branches"][:1]
    with pytest.raises(ValidationError):
        type(request).model_validate(value)


def test_hybrid_result_requires_one_fusion_proof_and_pointer_only_candidates() -> None:
    candidate = _candidate()
    result = SemanticRetrievalResultV1(
        request_id="request-001",
        correlation_id="correlation-001",
        organization_id="org-acme",
        plan_id="plan-001",
        status="SUCCEEDED",
        requested_mode="HYBRID",
        executed_mode="HYBRID",
        policy_checksum=C,
        binding_ref="binding-001",
        profile_roots=(A,),
        candidates=(candidate,),
        branch_outcomes=(
            BranchOutcomeV1(modality="LEXICAL", status="OK", attempt_count=1, search_call_count=1),
            BranchOutcomeV1(modality="DENSE", status="OK", attempt_count=1, search_call_count=1),
        ),
        fusion=FusionProofV1(),
        search_call_count=2,
    )
    dumped = result.model_dump(mode="json")
    assert dumped["fusion"]["k"] == 60
    assert dumped["candidates"][0]["hydration_status"] == "POINTER_ONLY"
    assert not {"text", "snippet", "page", "line", "span"} & set(dumped["candidates"][0])


def test_failure_is_not_no_match_and_has_safe_owner_code() -> None:
    result = SemanticRetrievalResultV1(
        request_id="request-001",
        correlation_id="correlation-001",
        organization_id="org-acme",
        plan_id="plan-001",
        status="POLICY_FILTER_UNSUPPORTED",
        requested_mode="LEXICAL",
        executed_mode="LEXICAL",
        policy_checksum=C,
        binding_ref="binding-001",
        profile_roots=(A,),
        branch_outcomes=(
            BranchOutcomeV1(
                modality="LEXICAL", status="FAILED", attempt_count=0, search_call_count=0
            ),
        ),
        search_call_count=0,
        error=SafeErrorV1(
            code="L4-M04-POLICY-FILTER-UNSUPPORTED",
            retryable=False,
            safe_message="mandatory policy dimension is unavailable",
        ),
    )
    assert result.status != "NO_MATCH"
