"""Credential-gated real PostgreSQL concurrency and restart harness."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from data_platform.layer2_processing.m08_quality_review.application.durable_review import (
    DurableReviewService,
)
from data_platform.layer2_processing.m08_quality_review.domain.decisions import ReviewDecision
from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask, TaskState
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.messaging_repositories import (
    SqlMessagingRepository,
)
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.models import Base
from data_platform.layer2_processing.m08_quality_review.infrastructure.db.unit_of_work import (
    SqlAlchemyUnitOfWork,
)

pytestmark = [pytest.mark.integration]


@pytest.mark.skipif(
    not os.getenv("L2_P1_POSTGRES_TEST_URL"),
    reason="BLOCKED_INFRASTRUCTURE: isolated PostgreSQL URL is not configured",
)
def test_real_postgres_competing_claim_and_decision_have_one_logical_effect(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    url = os.environ["L2_P1_POSTGRES_TEST_URL"]
    database = make_url(url).database or ""
    if "test" not in database.lower():
        pytest.fail("L2_P1_POSTGRES_TEST_URL must name an isolated test database")
    engine = create_engine(url, pool_pre_ping=True)
    Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)

    def factory() -> SqlAlchemyUnitOfWork:
        return SqlAlchemyUnitOfWork(sessions)

    service = DurableReviewService(factory)
    suffix = uuid4().hex
    organization_id, task_id = f"org-p1-{suffix}", f"task-{suffix}"
    service.create_task(
        organization_id,
        ReviewTask(
            task_id,
            "target",
            1,
            1,
            "REVIEWER",
            datetime.now(UTC) + timedelta(hours=1),
        ),
    )

    def attempt(reviewer: str) -> str:
        try:
            service.claim(organization_id, task_id, reviewer, f"lease-{reviewer}", 1)
        except ConflictError:
            return "CONFLICT"
        return "CLAIMED"

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = tuple(pool.map(attempt, ("alice", "bob")))
    assert sorted(outcomes) == ["CLAIMED", "CONFLICT"]

    restarted = DurableReviewService(factory)
    claimed = restarted.get_task(organization_id, task_id)
    assert claimed is not None and claimed.claimant_id is not None and claimed.lease_id is not None
    assert restarted.get_task(f"other-{organization_id}", task_id) is None

    def decide(decision_id: str) -> str:
        try:
            service.submit_decision(
                organization_id,
                task_id=task_id,
                decision=ReviewDecision(
                    decision_id,
                    task_id,
                    "APPROVE",
                    "VALID",
                    f"hash-{decision_id}",
                    claimed.claimant_id or "",
                ),
                claimant=claimed.claimant_id or "",
                lease_id=claimed.lease_id or "",
                expected_version=claimed.version,
                expected_target_version=1,
                expected_generation=1,
                input_binding_hash="binding",
            )
        except ConflictError:
            return "CONFLICT"
        return "ACCEPTED"

    with ThreadPoolExecutor(max_workers=2) as pool:
        decisions = tuple(pool.map(decide, (f"decision-a-{suffix}", f"decision-b-{suffix}")))
    assert sorted(decisions) == ["ACCEPTED", "CONFLICT"]
    with factory() as uow:
        stored = uow.quality_review.get_task(organization_id, task_id)
        assert stored is not None and stored.state == TaskState.APPROVED
        pending = uow.messaging.list_pending(organization_id)
        assert len(pending) == 1
        assert uow.quality_review.get_effect(organization_id, pending[0].event_id) is not None

    rollback_task_id = f"rollback-{suffix}"
    service.create_task(
        organization_id,
        ReviewTask(
            rollback_task_id,
            "rollback-target",
            1,
            1,
            "REVIEWER",
            datetime.now(UTC) + timedelta(hours=1),
        ),
    )
    rollback_claim = service.claim(
        organization_id, rollback_task_id, "rollback-reviewer", "rollback-lease", 1
    )

    def fail_outbox(self: SqlMessagingRepository, owner: str, record: object) -> None:
        raise RuntimeError("injected PostgreSQL outbox failure")

    monkeypatch.setattr(SqlMessagingRepository, "add_outbox", fail_outbox)
    with pytest.raises(RuntimeError, match="outbox failure"):
        service.submit_decision(
            organization_id,
            task_id=rollback_task_id,
            decision=ReviewDecision(
                f"rollback-decision-{suffix}",
                rollback_task_id,
                "APPROVE",
                "VALID",
                f"rollback-hash-{suffix}",
                "rollback-reviewer",
            ),
            claimant="rollback-reviewer",
            lease_id="rollback-lease",
            expected_version=rollback_claim.version,
            expected_target_version=1,
            expected_generation=1,
            input_binding_hash="rollback-binding",
        )
    with factory() as uow:
        rolled_back = uow.quality_review.get_task(organization_id, rollback_task_id)
        assert rolled_back is not None and rolled_back.state == TaskState.CLAIMED
        decision_id = f"rollback-decision-{suffix}"
        assert uow.quality_review.get_decision(organization_id, decision_id) is None
        assert uow.quality_review.get_effect(organization_id, decision_id) is None
    engine.dispose()
