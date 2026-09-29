"""HTTP helpers for F008 GET ProcessingRun status tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast
from uuid import UUID

from fastapi.testclient import TestClient

from data_platform.foundation.api.app import create_app
from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.layer2.api.v1.router import mount_layer2_v1_routes
from data_platform.layer2.application.use_cases.get_quality_report import GetQualityReport
from data_platform.layer2.application.use_cases.get_run import GetRun
from data_platform.layer2.application.use_cases.ingest_published_asset import IngestPublishedAsset
from data_platform.layer2.infrastructure.intake.file_policy import FileReaderDirectory
from data_platform.shared.kernel.clock import FixedClock
from integration.layer2.memory_store import FakePlanReader, MemoryIntakeStore
from unit.layer2.conftest_f008 import (
    NOW,
    TENANT,
    intake_policy,
    valid_plan_document,
    valid_published_event,
)

ENVIRONMENT_ID = "f001-test"
OWNER_ACTOR = "engineer-hr"
CROSS_ACTOR = "engineer-other"


def _scratch() -> Path:
    root = Path(__file__).resolve().parents[2] / "artifacts" / "f008-status"
    root.mkdir(parents=True, exist_ok=True)
    return root


def status_settings(*, tenant_id: str = TENANT) -> EnvironmentConfiguration:
    secret_root = _scratch() / "secrets"
    secret_root.mkdir(exist_ok=True)
    paths: dict[str, Path] = {}
    for name in ("operational", "crm", "token"):
        path = secret_root / name
        path.write_text(f"{name}-test-value", encoding="utf-8")
        paths[name] = path
    return EnvironmentConfiguration.model_validate(
        {
            "profile": "test",
            "environment_id": ENVIRONMENT_ID,
            "tenant_id": tenant_id,
            "compose_project": "data-platform-f008-status",
            "bind_host": "127.0.0.1",
            "api_port": 8000,
            "operational_identity": {
                "host": "operational-db",
                "port": 5432,
                "database": "platform",
            },
            "crm_identity": {"host": "crm-db", "port": 5432, "database": "crm_dev"},
            "operational_user": "platform_app",
            "crm_user": "crm_reader",
            "secret_root": secret_root,
            "operational_password_file": paths["operational"],
            "crm_password_file": paths["crm"],
            "dev_token_file": paths["token"],
            "broker_url": "redis://redis:6379/0",
        }
    )


def status_headers(
    *,
    tenant_id: str = TENANT,
    actor_id: str = OWNER_ACTOR,
) -> dict[str, str]:
    return {
        "Authorization": "Bearer token-test-value",
        "X-Environment-ID": ENVIRONMENT_ID,
        "X-Tenant-ID": tenant_id,
        "X-Correlation-ID": "33333333-3333-4333-8333-333333333333",
        "X-Actor-ID": actor_id,
    }


def ingest_valid_run(store: MemoryIntakeStore) -> UUID:
    result = IngestPublishedAsset(
        store, FakePlanReader(valid_plan_document()), intake_policy(), FixedClock(NOW)
    ).execute(valid_published_event())
    return result.run_id


def status_client(store: MemoryIntakeStore) -> TestClient:
    app = create_app(settings=cast(Any, status_settings()), clock=FixedClock(NOW))
    mount_layer2_v1_routes(
        app,
        intake_store=store,
        readers=FileReaderDirectory(),
        get_run=GetRun(store),
        get_quality_report=GetQualityReport(store),
    )
    return TestClient(app)
