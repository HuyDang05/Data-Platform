import json
from pathlib import Path

import pytest
from celery import Celery
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer3_storage.m01_curated_store.ports import ReferenceValidationResult
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)
from data_platform.layer3_storage.wiring.composition import build_layer3_composition
from data_platform.layer3_storage.wiring.materialization import MaterializationRouter
from data_platform.layer3_storage.wiring.workers import (
    MATERIALIZATION_TASK,
    register_layer3_materialization_task,
)


def _settings(enabled: bool) -> EnvironmentConfiguration:
    return EnvironmentConfiguration.model_construct(enable_layer3_curated_runtime=enabled)


class _References:
    def validate(self, **values: object) -> ReferenceValidationResult:
        refs = values["reference_ids"]
        assert isinstance(refs, tuple)
        return ReferenceValidationResult(True, refs)


class _Writer:
    def __init__(self) -> None:
        self.calls = 0

    def write(self, request: CuratedWriteRequestV1) -> CuratedWriteResultV1:
        self.calls += 1
        return CuratedWriteResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            artifact_id=request.artifact_id,
            artifact_version=request.artifact_version,
            page_key=request.page_key,
            status="COMMITTED",
            accepted_count=len(request.items),
            inserted_count=len(request.items),
            unchanged_count=0,
            rejected_count=0,
            item_root="a" * 64,
            page_checksum=request.page_checksum,
            committed_at="2026-11-20T00:00:00Z",
        )


@pytest.mark.unit
def test_composition_is_truthful_when_off_or_waiting_for_l3_m04() -> None:
    factory = sessionmaker(bind=create_engine("sqlite://"), class_=Session)
    assert (
        build_layer3_composition(settings=_settings(False), session_factory=factory).status
        == "NOT_CONFIGURED"
    )
    assert (
        build_layer3_composition(settings=_settings(True), session_factory=factory).status
        == "WAITING_FOR_L3_M04"
    )
    available = build_layer3_composition(
        settings=_settings(True),
        session_factory=factory,
        reference_validation=_References(),
        cursor_signing_key=b"k" * 32,
    )
    assert available.status == "AVAILABLE" and available.materialization is not None


@pytest.mark.unit
def test_worker_registration_is_bounded_and_routes_exact_request() -> None:
    app = Celery("layer3-test", broker="memory://")
    writer = _Writer()
    register_layer3_materialization_task(app, MaterializationRouter(writer))
    assert MATERIALIZATION_TASK in app.tasks
    path = Path("specs/l3-m01-curated-store/contracts/examples/curated-write-v1.json")
    raw = json.loads(path.read_text())["valid"]
    result = app.tasks[MATERIALIZATION_TASK].run(raw)
    assert result["status"] == "COMMITTED" and writer.calls == 1
    with pytest.raises(ValueError):
        register_layer3_materialization_task(
            Celery("bad-worker", broker="memory://"),
            MaterializationRouter(writer),
            soft_time_limit=60,
            hard_time_limit=30,
        )
