from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import sessionmaker

from data_platform.layer2.quality_review.application.durable_review import DurableReviewService
from data_platform.layer2.quality_review.domain.reviews import ReviewTask, TaskState
from data_platform.layer2.quality_review.infrastructure.db.models import Base
from data_platform.layer2.quality_review.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from data_platform.layer5.management_gateway.api import create_layer2_quality_v2_router
from data_platform.layer5.management_gateway.api_v2 import TrustedPrincipalMiddleware
from data_platform.layer5.management_gateway.layer2_quality_runtime import Layer2QualityRuntime

ZERO = "0" * 64


class _Secret:
    def get_secret_value(self) -> str:
        return "trusted-token"


@dataclass(frozen=True)
class _Settings:
    environment_id: str = "test-environment"
    tenant_id: str = "org-a"

    def development_token(self) -> _Secret:
        return _Secret()


def _engine(database: Path, schema: Path) -> Engine:
    engine = create_engine(f"sqlite+pysqlite:///{database}")

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: object, _: object) -> None:
        dbapi_connection.execute(f"ATTACH DATABASE '{schema.as_posix()}' AS layer2_processing")  # type: ignore[attr-defined]

    return engine


def _factory(engine: Engine) -> Callable[[], SqlAlchemyUnitOfWork]:
    sessions = sessionmaker(engine, expire_on_commit=False)
    return lambda: SqlAlchemyUnitOfWork(sessions)


def test_verified_http_decision_survives_restart_and_has_real_outbox(tmp_path: Path) -> None:
    database, schema = tmp_path / "main.db", tmp_path / "layer2.db"
    first = _engine(database, schema)
    Base.metadata.create_all(first)
    factory = _factory(first)
    service = DurableReviewService(factory)
    service.create_task(
        "org-a",
        ReviewTask(
            "task-1",
            "target-1",
            1,
            1,
            "REVIEWER",
            datetime.now(UTC) + timedelta(hours=1),
            owner_module="L2-M05",
            target_checksum=ZERO,
            root_run_id="run-1",
        ),
    )
    app = FastAPI()
    app.state.layer2_quality_runtime = Layer2QualityRuntime(factory)
    app.add_middleware(TrustedPrincipalMiddleware, settings=_Settings())
    app.include_router(create_layer2_quality_v2_router())
    client = TestClient(app)
    headers = {"Authorization": "Bearer trusted-token"}

    listed = client.get(
        "/api/management/v2/layer2/review-tasks",
        headers=headers,
        params={"organization_id": "org-a", "limit": 1},
    )
    assert listed.status_code == 200
    assert listed.json()["items"][0]["task_id"] == "task-1"
    preview = client.get(
        "/api/management/v2/layer2/review-tasks/task-1/evidence-preview",
        headers=headers,
        params={"organization_id": "org-a"},
    )
    assert preview.status_code == 200
    assert preview.json()["preview"] is None
    assert preview.json()["redaction"] == "RAW_CONTENT_PII_AND_VECTORS_OMITTED"

    claim = client.post(
        "/api/management/v2/layer2/review-tasks/task-1/claim",
        headers={**headers, "X-Roles": "ADMINISTRATOR", "X-Principal-ID": "forged"},
        json={
            "organization_id": "org-a",
            "expected_task_version": 1,
            "lease_id": "lease-1",
        },
    )
    assert claim.status_code == 200
    assert claim.json()["claimant_id"] == "local-developer"
    decision_body = {
        "organization_id": "org-a",
        "expected_task_version": 2,
        "lease_id": "lease-1",
        "action": "APPROVE",
        "reason_code": "VALID",
        "expected_target_version": 1,
        "expected_generation": 1,
        "input_binding_hash": "1" * 64,
    }
    accepted = client.post(
        "/api/management/v2/layer2/review-tasks/task-1/decisions",
        headers={**headers, "Idempotency-Key": "decision-1"},
        json=decision_body,
    )
    assert accepted.status_code == 202
    assert accepted.json()["decision_state"] == "ACCEPTED"
    duplicate = client.post(
        "/api/management/v2/layer2/review-tasks/task-1/decisions",
        headers={**headers, "Idempotency-Key": "decision-1"},
        json=decision_body,
    )
    assert duplicate.status_code == 202
    assert duplicate.json()["outcome_id"] == accepted.json()["outcome_id"]
    conflicting_retry = client.post(
        "/api/management/v2/layer2/review-tasks/task-1/decisions",
        headers={**headers, "Idempotency-Key": "decision-1"},
        json={**decision_body, "reason_code": "DIFFERENT"},
    )
    assert conflicting_retry.status_code == 409
    stale_browser = client.post(
        "/api/management/v2/layer2/review-tasks/task-1/decisions",
        headers={**headers, "Idempotency-Key": "decision-2"},
        json=decision_body,
    )
    assert stale_browser.status_code == 409
    first.dispose()

    restarted = _engine(database, schema)
    restarted_factory = _factory(restarted)
    with restarted_factory() as uow:
        task = uow.quality_review.get_task("org-a", "task-1")
        assert task is not None and task.state == TaskState.APPROVED
        assert uow.quality_review.get_decision("org-a", "decision-1") is not None
        assert uow.quality_review.get_effect("org-a", "decision-1") is not None
        pending = uow.messaging.list_pending("org-a")
        assert len(pending) == 1 and pending[0].payload is not None
        assert uow.quality_review.get_task("org-b", "task-1") is None
    restarted.dispose()
