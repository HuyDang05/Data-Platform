from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID

import pytest

from data_platform.demo.management_console import (
    CreatePostgreSQLSourceRequest,
    DemoManagementService,
)
from data_platform.demo.runtime import local_demo_build

pytestmark = pytest.mark.unit
SOURCE_ID = UUID("018f0000-0000-7000-8000-000000000001")


class _UseCase:
    def __init__(self, result: object) -> None:
        self.result = result
        self.calls: list[tuple[object, ...]] = []

    def execute(self, *args: object) -> object:
        self.calls.append(args)
        return self.result


class _Workflow:
    def __init__(self) -> None:
        self.validated = False
        self.discovered = False
        self.published = False
        self.validation_run_id = UUID("018f0000-0000-7000-8000-000000000010")
        self.discovery_run_id = UUID("018f0000-0000-7000-8000-000000000011")
        self.candidate_id = UUID("018f0000-0000-7000-8000-000000000012")

    def request_validation(self, *_: object) -> UUID:
        self.validated = True
        return self.validation_run_id

    def get_validation(self, _: UUID) -> dict[str, object]:
        return {"status": "SUCCEEDED", "steps": [], "error_code": None}

    def request_discovery(self, *_: object) -> UUID:
        self.discovered = True
        return self.discovery_run_id

    def get_discovery(self, _: UUID) -> dict[str, object]:
        return {
            "candidate_id": str(self.candidate_id),
            "change_type": "INITIAL",
            "fingerprint": "a" * 64,
        }

    def candidate_structure(self, _: UUID) -> list[dict[str, object]]:
        return [
            {
                "kind": "COLUMN",
                "identity": "public.customers.id",
                "ordinal": 1,
                "attributes": {"native_type": "uuid", "nullable": False},
            },
            {
                "kind": "COLUMN",
                "identity": "public.customers.email",
                "ordinal": 2,
                "attributes": {"native_type": "text", "nullable": True},
            },
        ]

    def latest_source_status(self, _: UUID) -> dict[str, object]:
        return {
            "validation_status": "SUCCEEDED" if self.validated else "PENDING",
            "discovery_status": "SUCCEEDED" if self.discovered else "PENDING",
            "classification": "INITIAL",
            "candidate_id": str(self.candidate_id) if self.discovered else None,
            "published_config_version": 1 if self.published else None,
            "can_publish": self.validated and self.discovered and not self.published,
        }

    def publish_candidate(self, *_: object) -> dict[str, object]:
        self.published = True
        return {
            "candidate_id": str(self.candidate_id),
            "manifest_id": str(UUID(int=20)),
            "reference_id": str(UUID(int=21)),
            "change_type": "INITIAL",
            "replayed": False,
        }


def _service() -> tuple[DemoManagementService, object, _Workflow]:
    config_id = UUID("018f0000-0000-7000-8000-000000000004")
    config = {
        "config_version_id": str(config_id),
        "version_no": 1,
        "endpoint": {
            "host": "db.example.supabase.co",
            "port": 5432,
            "database": "postgres",
            "tls_mode": "VERIFY_FULL",
        },
        "scope": {"include_schemas": ["public"]},
    }
    container = SimpleNamespace(
        clock=SimpleNamespace(now=lambda: datetime.now(UTC)),
        register_source=_UseCase(
            SimpleNamespace(body={"source_id": str(SOURCE_ID), "source_key": "supabase-demo"})
        ),
        list_sources=_UseCase(SimpleNamespace(items=(), next_cursor=None)),
        get_source=_UseCase(
            SimpleNamespace(
                source_id=SOURCE_ID,
                etag='"source-v1"',
                lifecycle=SimpleNamespace(value="DRAFT"),
                published_config_version=None,
            )
        ),
        get_config_history=_UseCase((config,)),
        publish_config_version=_UseCase(
            SimpleNamespace(
                body={
                    "source_id": str(SOURCE_ID),
                    "lifecycle": "ACTIVE",
                    "published_config_version": 1,
                }
            )
        ),
        create_config_version=_UseCase(
            SimpleNamespace(body={"source_id": str(SOURCE_ID), "version_no": 2})
        ),
        update_source=_UseCase(
            SimpleNamespace(
                body={
                    "source_id": str(SOURCE_ID),
                    "source_key": "supabase-demo",
                    "business_owner_id": "demo-data-owner",
                }
            )
        ),
    )
    settings = SimpleNamespace(
        tenant_id="tenant-development",
        operational_identity=SimpleNamespace(
            host="db.example.supabase.co", port=5432, database="postgres"
        ),
        operational_user="postgres.project",
        operational_password=lambda: SimpleNamespace(get_secret_value=lambda: "server-secret"),
    )
    workflow = _Workflow()
    return DemoManagementService(container, settings, workflow), container, workflow


def test_service_uses_m01_and_server_side_credential() -> None:
    service, container, workflow = _service()

    profile = service.connection_profile()
    listing = service.list_sources()
    created = service.create_source(
        CreatePostgreSQLSourceRequest(
            source_key="supabase-demo",
            display_name="Supabase Demo",
            include_schemas=["public"],
        ),
        idempotency_key="create-1",
    )
    validated = service.validate_source(SOURCE_ID)

    assert profile["database"] == "postgres"
    assert listing == []
    assert service.credential_ref_id.version == 5
    assert created["source_id"] == str(SOURCE_ID)
    assert container.register_source.calls
    assert validated["status"] == "AVAILABLE"
    assert workflow.validated is True
    assert "password" not in created


def test_service_normalizes_real_column_rows_into_schema_tree() -> None:
    service, _, workflow = _service()

    result = service.discover_source(SOURCE_ID)

    assert workflow.discovered is True
    assert result == {
        "schemas": [
            {
                "name": "public",
                "tables": [
                    {
                        "name": "customers",
                        "columns": [
                            {
                                "name": "id",
                                "ordinal_position": 1,
                                "data_type": "uuid",
                                "nullable": False,
                            },
                            {
                                "name": "email",
                                "ordinal_position": 2,
                                "data_type": "text",
                                "nullable": True,
                            },
                        ],
                    }
                ],
            }
        ],
        "column_count": 2,
        "truncated": False,
        "run_id": str(workflow.discovery_run_id),
        "candidate_id": str(workflow.candidate_id),
        "classification": "INITIAL",
        "fingerprint": "a" * 64,
    }


def test_publish_requires_real_validation_and_discovery_then_uses_m01() -> None:
    service, _, workflow = _service()

    before = service.publication_status(SOURCE_ID)
    service.validate_source(SOURCE_ID)
    service.discover_source(SOURCE_ID)
    ready = service.publication_status(SOURCE_ID)
    receipt = service.publish_source(SOURCE_ID, idempotency_key="publish-1")

    assert before["can_publish"] is False
    assert before["failed_gates"] == ["VALIDATION_REQUIRED", "DISCOVERY_REQUIRED"]
    assert ready["can_publish"] is True
    assert workflow.published is True
    assert receipt["status"] == "PUBLISHED"
    assert receipt["published_config_version"] == 1


def test_prepare_demo_data_repairs_missing_business_owner_idempotently() -> None:
    service, container, _ = _service()
    service.list_sources = lambda: [  # type: ignore[method-assign]
        {
            "source_id": str(SOURCE_ID),
            "source_key": "supabase-demo",
            "business_owner_id": None,
        }
    ]

    source = service.prepare_demo_source()

    assert source["business_owner_id"] == "demo-data-owner"
    assert container.update_source.calls


def test_demo_has_an_explicit_non_production_build_identity() -> None:
    build = local_demo_build()

    assert build.source_revision == "0" * 40
    assert build.supported_migration_heads == frozenset({"f000_0001"})
