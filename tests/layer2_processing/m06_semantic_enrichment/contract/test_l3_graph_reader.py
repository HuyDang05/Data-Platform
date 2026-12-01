import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ExactSemanticArtifactRefV1,
    SemanticBatchPageV1,
    SemanticBatchReadRequestV1,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters import (
    accepted_references,
)

SHA = "a" * 64


def _ref(disposition: str = "ACCEPTED") -> ExactSemanticArtifactRefV1:
    return ExactSemanticArtifactRefV1(
        organization_id="org-1",
        artifact_id="artifact-1",
        logical_id="logical-1",
        version=1,
        artifact_kind="RELATIONSHIP_CLAIM",
        checksum=SHA,
        disposition=disposition,
        acceptance_basis="MACHINE" if disposition == "ACCEPTED" else None,
    )


@pytest.mark.contract
def test_l3_m03_is_accepted_only_and_existing_consumers_remain_valid() -> None:
    request = SemanticBatchReadRequestV1(
        organization_id="org-1",
        consumer_module="L3-M03",
        batch_id="batch-1",
        batch_version=1,
        collection_root=SHA,
    )
    page = SemanticBatchPageV1(
        organization_id="org-1",
        batch_id="batch-1",
        batch_version=1,
        page_number=1,
        view="ACCEPTED_ONLY",
        items=(_ref(),),
        page_root=SHA,
    )
    assert request.view == "ACCEPTED_ONLY"
    assert accepted_references(page) == {"artifact-1": SHA}
    assert (
        SemanticBatchReadRequestV1(
            organization_id="org-1",
            consumer_module="L3-M01",
            batch_id="batch-1",
            batch_version=1,
            collection_root=SHA,
        ).consumer_module
        == "L3-M01"
    )


@pytest.mark.contract
def test_l3_m03_rejects_all_and_nonaccepted_items() -> None:
    with pytest.raises(ValidationError):
        SemanticBatchReadRequestV1(
            organization_id="org-1",
            consumer_module="L3-M03",
            batch_id="batch-1",
            batch_version=1,
            collection_root=SHA,
            view="ALL",
        )
    with pytest.raises(ValidationError):
        SemanticBatchPageV1(
            organization_id="org-1",
            batch_id="batch-1",
            batch_version=1,
            page_number=1,
            view="ACCEPTED_ONLY",
            items=(_ref("REJECTED"),),
            page_root=SHA,
        )
