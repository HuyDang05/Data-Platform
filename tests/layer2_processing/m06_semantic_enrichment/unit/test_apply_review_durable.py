"""M06 applies M08 ACCEPT/REJECT outcomes on durable (public-shaped) artifacts."""

from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha256
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ApplySemanticReviewRequestV1,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1.batches import (
    SemanticBatchReadRequestV1,
)
from data_platform.layer2_processing.m08_quality_review.public.v1.review import (
    ReviewOutcomeV1,
    ReviewRunBindingV1,
    ReviewTargetV1,
)
from tests.layer2_processing.m06_semantic_enrichment.unit.test_rule_only_step import ORG, _World
from tests.layer2_processing.m06_semantic_enrichment.unit.test_rule_only_step import (
    world as m06_world,  # noqa: F401 - shared M06 world fixture
)


def _outcome(
    item: Any, action: str, outcome_id: str, *, checksum: str | None = None
) -> ReviewOutcomeV1:
    return ReviewOutcomeV1(
        organization_id=ORG,
        outcome_id=outcome_id,
        requirement_id=item.artifact_id,
        target=ReviewTargetV1(
            organization_id=ORG,
            owner="L2-M06",
            kind=str(item.artifact_kind.value),
            object_id=item.artifact_id,
            version=item.version,
            checksum=checksum or item.checksum,
        ),
        binding=ReviewRunBindingV1(
            run_id=UUID(int=1),
            step_id=UUID(int=2),
            generation=0,
            input_root="a" * 64,
            fencing_token=1,
        ),
        action=action,  # type: ignore[arg-type]
        reviewer_ref="reviewer",
        decided_at=datetime(2026, 11, 19, tzinfo=UTC),
        outcome_checksum=sha256(outcome_id.encode()).hexdigest(),
    )


def test_accept_creates_a_human_reviewed_successor_and_moves_the_head(
    m06_world: _World,  # noqa: F811
) -> None:
    world = m06_world
    status = world.run("document")
    (batch,) = status.output_artifacts
    page = world.semantic.reader.read_page(
        SemanticBatchReadRequestV1(
            organization_id=ORG,
            consumer_module="L2-M08",
            batch_id=str(batch.artifact_id),
            batch_version=batch.artifact_version,
            collection_root=batch.checksum_sha256,
            view="ALL",
        )
    )
    pending = [item for item in page.items if item.disposition == "REVIEW_REQUIRED"]
    assert pending, "the fixture document has review-required semantics"
    item = pending[0]
    apply = world.semantic.apply_review
    assert apply is not None

    stale = apply(
        ApplySemanticReviewRequestV1(
            organization_id=ORG,
            outcome=_outcome(item, "ACCEPT", "stale-1", checksum="0" * 64),
            expected_artifact_root=batch.checksum_sha256,
        )
    )
    assert stale.application_state == "REJECTED_STALE"

    receipt = apply(
        ApplySemanticReviewRequestV1(
            organization_id=ORG,
            outcome=_outcome(item, "ACCEPT", "outcome-1"),
            expected_artifact_root=batch.checksum_sha256,
        )
    )
    assert receipt.application_state == "APPLIED" and receipt.result_object_id
    # Idempotent per outcome id, and queryable after a lost acknowledgement.
    assert apply.query(ORG, "outcome-1") == receipt
    again = apply(
        ApplySemanticReviewRequestV1(
            organization_id=ORG,
            outcome=_outcome(item, "ACCEPT", "outcome-1"),
            expected_artifact_root=batch.checksum_sha256,
        )
    )
    assert again == receipt
    (successor,) = world.semantic.reader.read_artifacts(
        ORG,
        [
            item.model_copy(
                update={
                    "artifact_id": receipt.result_object_id,
                    "version": item.version + 1,
                    "checksum": receipt.result_checksum,
                    "disposition": "ACCEPTED",
                    "acceptance_basis": "HUMAN_REVIEWED",
                }
            )
        ],
    )
    assert successor.artifact.version == item.version + 1
    assert successor.artifact.predecessor.object_id == item.artifact_id
    assert successor.artifact.disposition.state == "ACCEPTED"
    assert successor.artifact.disposition.applied_review_receipt.object_id == "outcome-1"
    with world.semantic.uow_factory() as uow:
        head = uow.store.get("artifact_heads", ORG, item.logical_id)
    assert head["artifact_id"] == receipt.result_object_id
    # The reviewed version is no longer the head: deciding it again is stale.
    late = apply(
        ApplySemanticReviewRequestV1(
            organization_id=ORG,
            outcome=_outcome(item, "REJECT", "outcome-2"),
            expected_artifact_root=batch.checksum_sha256,
        )
    )
    assert late.application_state == "REJECTED_STALE"
