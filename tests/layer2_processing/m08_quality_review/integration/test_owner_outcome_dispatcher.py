from datetime import UTC, datetime, timedelta

from data_platform.layer2_processing.m08_quality_review.application.outcomes import (
    build_review_outcome,
)
from data_platform.layer2_processing.m08_quality_review.composition import compose_m08
from data_platform.layer2_processing.m08_quality_review.domain.decisions import ReviewDecision
from data_platform.layer2_processing.m08_quality_review.domain.effects import EffectState
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.public.v1.common import ExactRefV1
from data_platform.layer2_processing.m08_quality_review.public.v2 import (
    AppliedReviewReceiptV2,
    ReviewOutcomeV2,
)

ZERO = "0" * 64


def test_durable_outbox_dispatches_owner_once_and_reconciles_receipt() -> None:
    calls: list[str] = []

    def apply_owner(outcome: ReviewOutcomeV2) -> AppliedReviewReceiptV2:
        calls.append(outcome.outcome_id)
        return AppliedReviewReceiptV2(
            organization_id=outcome.organization_id,
            receipt_id="receipt-1",
            owner_module="L2-M05",
            outcome_id=outcome.outcome_id,
            old_target_ref=outcome.target_ref,
            new_target_ref=ExactRefV1(id="target-2", version=2, checksum="1" * 64),
            application_state="APPLIED",
            applied_revision=2,
            input_binding_hash=outcome.input_binding_hash,
            result_checksum="2" * 64,
            applied_at=datetime.now(UTC),
        )

    composition = compose_m08(owner_handlers={"L2-M05": apply_owner})
    task = ReviewTask(
        "task-1",
        "target-1",
        1,
        1,
        "REVIEWER",
        datetime.now(UTC) + timedelta(hours=1),
        owner_module="L2-M05",
        target_checksum=ZERO,
        root_run_id="run-1",
    )
    composition.durable_review.create_task("org-a", task)
    claimed = composition.durable_review.claim("org-a", task.task_id, "reviewer-1", "lease-1", 1)
    decision = ReviewDecision("decision-1", "task-1", "APPROVE", "VALID", "3" * 64, "reviewer-1")
    outcome = build_review_outcome(
        organization_id="org-a",
        task=claimed,
        decision=decision,
        input_binding_hash="4" * 64,
        principal_roles=frozenset({"REVIEWER"}),
    )
    composition.durable_review.submit_decision(
        "org-a",
        task_id=task.task_id,
        decision=decision,
        claimant="reviewer-1",
        lease_id="lease-1",
        expected_version=claimed.version,
        expected_target_version=1,
        expected_generation=1,
        input_binding_hash="4" * 64,
        outcome=outcome,
    )

    assert composition.owner_dispatcher.dispatch_pending("org-a") == 1
    assert composition.owner_dispatcher.dispatch_pending("org-a") == 0
    assert calls == ["decision-1"]
    with composition.uow_factory() as uow:
        effect = uow.quality_review.get_effect("org-a", "decision-1")
        assert effect is not None and effect.state == EffectState.APPLIED
        assert effect.receipt is not None and effect.receipt.result_id == "target-2"
        assert uow.messaging.list_pending("org-a") == ()
