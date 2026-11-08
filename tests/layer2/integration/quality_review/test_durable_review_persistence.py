from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import sessionmaker

from data_platform.layer2.quality_review.application.durable_review import DurableReviewService
from data_platform.layer2.quality_review.domain.decisions import ReviewDecision
from data_platform.layer2.quality_review.domain.errors import ReworkLimitError
from data_platform.layer2.quality_review.domain.reviews import ReviewTask, TaskState
from data_platform.layer2.quality_review.infrastructure.db.messaging_repositories import (
    SqlMessagingRepository,
)
from data_platform.layer2.quality_review.infrastructure.db.models import Base
from data_platform.layer2.quality_review.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from data_platform.layer5.management_gateway.layer2_quality_runtime import Layer2QualityRuntime

pytestmark = pytest.mark.integration


def _engine(database: Path, schema: Path) -> Engine:
    engine = create_engine(f"sqlite+pysqlite:///{database}")

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    return engine


def _factory(engine: Engine) -> Callable[[], SqlAlchemyUnitOfWork]:
    sessions = sessionmaker(engine, expire_on_commit=False)
    return lambda: SqlAlchemyUnitOfWork(sessions)


def _task() -> ReviewTask:
    return ReviewTask(
        "task-1",
        "target-1",
        1,
        1,
        "REVIEWER",
        datetime.now(UTC) + timedelta(hours=1),
    )


def _decision() -> ReviewDecision:
    return ReviewDecision(
        "decision-1", "task-1", "APPROVE", "VALID", "request-hash-1", "reviewer-1"
    )


def test_decision_effect_and_outbox_survive_new_engine_process(tmp_path: Path) -> None:
    database, schema = tmp_path / "main.db", tmp_path / "layer2.db"
    first = _engine(database, schema)
    Base.metadata.create_all(first)
    service = DurableReviewService(_factory(first))
    service.create_task("org-a", _task())
    claimed = service.claim("org-a", "task-1", "reviewer-1", "lease-1", 1)
    terminal, decision, effect = service.submit_decision(
        "org-a",
        task_id="task-1",
        decision=_decision(),
        claimant="reviewer-1",
        lease_id="lease-1",
        expected_version=claimed.version,
        expected_target_version=1,
        expected_generation=1,
        input_binding_hash="binding-1",
    )
    assert terminal.state == TaskState.APPROVED
    assert decision.decision_id == effect.outcome_id == "decision-1"
    first.dispose()

    restarted = _engine(database, schema)
    restarted_factory = _factory(restarted)
    restarted_service = DurableReviewService(restarted_factory)
    persisted = restarted_service.get_task("org-a", "task-1")
    assert persisted is not None and persisted.state == TaskState.APPROVED
    assert restarted_service.get_task("org-b", "task-1") is None
    runtime = Layer2QualityRuntime(restarted_factory)
    projected = runtime.get_task("org-a", "task-1")
    assert projected is not None and runtime.project(projected)["state"] == "APPROVED"
    assert runtime.get_task("org-b", "task-1") is None
    with restarted_factory() as uow:
        assert uow.quality_review.get_decision("org-a", "decision-1") == decision
        assert uow.quality_review.get_effect("org-a", "decision-1") == effect
        pending = uow.messaging.list_pending("org-a")
        assert len(pending) == 1 and pending[0].event_id == "decision-1"
        assert uow.messaging.list_pending("org-b") == ()
    restarted.dispose()


def test_management_projection_requires_durable_authority() -> None:
    with pytest.raises(ValueError, match="durable M08"):
        Layer2QualityRuntime()


def test_duplicate_decision_reuses_one_effect_and_one_outbox(tmp_path: Path) -> None:
    engine = _engine(tmp_path / "main.db", tmp_path / "layer2.db")
    Base.metadata.create_all(engine)
    factory = _factory(engine)
    service = DurableReviewService(factory)
    service.create_task("org-a", _task())
    claimed = service.claim("org-a", "task-1", "reviewer-1", "lease-1", 1)
    arguments = dict(
        task_id="task-1",
        decision=_decision(),
        claimant="reviewer-1",
        lease_id="lease-1",
        expected_version=claimed.version,
        expected_target_version=1,
        expected_generation=1,
        input_binding_hash="binding-1",
    )
    first = service.submit_decision("org-a", **arguments)
    second = service.submit_decision("org-a", **arguments)
    assert second == first
    with factory() as uow:
        assert len(uow.messaging.list_pending("org-a")) == 1
    engine.dispose()


def test_outbox_failure_rolls_back_task_decision_and_effect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    engine = _engine(tmp_path / "main.db", tmp_path / "layer2.db")
    Base.metadata.create_all(engine)
    factory = _factory(engine)
    service = DurableReviewService(factory)
    service.create_task("org-a", _task())
    claimed = service.claim("org-a", "task-1", "reviewer-1", "lease-1", 1)

    def fail_outbox(self: SqlMessagingRepository, organization_id: str, record: object) -> None:
        raise RuntimeError("injected outbox failure")

    monkeypatch.setattr(SqlMessagingRepository, "add_outbox", fail_outbox)
    with pytest.raises(RuntimeError, match="injected"):
        service.submit_decision(
            "org-a",
            task_id="task-1",
            decision=_decision(),
            claimant="reviewer-1",
            lease_id="lease-1",
            expected_version=claimed.version,
            expected_target_version=1,
            expected_generation=1,
            input_binding_hash="binding-1",
        )
    with factory() as uow:
        task = uow.quality_review.get_task("org-a", "task-1")
        assert task is not None and task.state == TaskState.CLAIMED
        assert uow.quality_review.get_decision("org-a", "decision-1") is None
        assert uow.quality_review.get_effect("org-a", "decision-1") is None
        assert uow.messaging.list_pending("org-a") == ()
    engine.dispose()


def test_rework_limit_is_durable_across_successor_tasks_and_restart(tmp_path: Path) -> None:
    database, schema = tmp_path / "main.db", tmp_path / "layer2.db"
    engine = _engine(database, schema)
    Base.metadata.create_all(engine)
    factory = _factory(engine)
    service = DurableReviewService(factory)

    for index in range(1, 4):
        task = ReviewTask(
            f"task-{index}",
            f"target-{index}",
            index,
            index,
            "REVIEWER",
            datetime.now(UTC) + timedelta(hours=1),
            root_run_id="run-1",
            root_target_id="root-target",
        )
        service.create_task("org-a", task)
        claimed = service.claim(
            "org-a", task.task_id, "reviewer-1", f"lease-{index}", 1
        )
        arguments = dict(
            task_id=task.task_id,
            decision=ReviewDecision(
                f"decision-{index}",
                task.task_id,
                "REWORK",
                "NEEDS_REWORK",
                f"request-{index}",
                "reviewer-1",
            ),
            claimant="reviewer-1",
            lease_id=f"lease-{index}",
            expected_version=claimed.version,
            expected_target_version=index,
            expected_generation=index,
            input_binding_hash=f"binding-{index}",
        )
        if index < 3:
            service.submit_decision("org-a", **arguments)
        else:
            with pytest.raises(ReworkLimitError, match="manual escalation"):
                service.submit_decision("org-a", **arguments)
    engine.dispose()

    restarted = _engine(database, schema)
    with _factory(restarted)() as uow:
        lineage = uow.quality_review.get_rework_lineage("org-a", "root-target")
        assert lineage is not None and lineage.content_cycles == 2
        third = uow.quality_review.get_task("org-a", "task-3")
        assert third is not None and third.state == TaskState.CLAIMED
        assert uow.quality_review.get_decision("org-a", "decision-3") is None
    restarted.dispose()
