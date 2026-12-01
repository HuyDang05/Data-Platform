import pytest

from data_platform.layer3_storage.m01_curated_store.domain.artifacts import AcceptedSemanticFact

SHA = "d" * 64


@pytest.mark.unit
def test_only_accepted_facts_with_processors_subjects_and_evidence_materialize() -> None:
    fact = AcceptedSemanticFact(
        organization_id="org-1",
        fact_id="fact-1",
        fact_key="customer.segment",
        version=2,
        predecessor_fact_id="fact-v1",
        value="vip",
        subject_ids=("customer-1",),
        processors=("MODEL",),
        confidence_bp=9200,
        disposition="ACCEPTED",
        acceptance_basis="HUMAN_REVIEWED",
        review_receipt_reference="review-1",
        evidence_reference_ids=("evidence-1",),
        artifact_checksum=SHA,
    )
    assert fact.version == 2 and fact.review_receipt_reference == "review-1"


@pytest.mark.unit
@pytest.mark.parametrize("disposition", ["REJECTED", "REVIEW_REQUIRED", "SUPERSEDED"])
def test_rejected_pending_or_superseded_facts_are_forbidden(disposition: str) -> None:
    with pytest.raises(ValueError):
        AcceptedSemanticFact(
            "org-1",
            "fact-1",
            "key",
            1,
            None,
            "value",
            ("customer-1",),
            ("RULE",),
            9000,
            disposition,
            "MACHINE",
            None,
            ("evidence-1",),
            SHA,
        )


@pytest.mark.unit
def test_fact_requires_evidence_and_human_review_basis() -> None:
    with pytest.raises(ValueError):
        AcceptedSemanticFact(
            "org-1",
            "fact-1",
            "key",
            1,
            None,
            "value",
            ("customer-1",),
            ("RULE",),
            9000,
            "ACCEPTED",
            "HUMAN_REVIEWED",
            None,
            (),
            SHA,
        )
