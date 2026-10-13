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
from data_platform.layer1.source_registry.application.ports.facts import PublishFact

pytestmark = pytest.mark.unit
SOURCE_ID = UUID("018f0000-0000-7000-8000-000000000001")


class _UseCase:
    def __init__(self, result: object) -> None:
        self.result = result
        self.calls: list[tuple[object, ...]] = []

    def execute(self, *args: object) -> object:
        self.calls.append(args)
        return self.result


class _Adapter:
    def __init__(self) -> None:
        self.connection_info: dict[str, object] = {}
        self.schemas: tuple[str, ...] = ()

    def validate(self, connection_info: dict[str, object]) -> dict[str, object]:
        self.connection_info = connection_info
        return {"status": "AVAILABLE", "database": "postgres"}

    def discover(
        self,
        connection_info: dict[str, object],
        *,
        include_schemas: tuple[str, ...],
        page_size: int,
    ) -> list[tuple[object, ...]]:
        del page_size
        self.connection_info = connection_info
        self.schemas = include_schemas
        return [
            ("public", "customers", "id", 1, "uuid", "NO"),
            ("public", "customers", "email", 2, "text", "YES"),
        ]


class _PublishFacts:
    def __init__(self) -> None:
        self.values: dict[tuple[UUID, UUID], PublishFact] = {}

    def record_validation(self, source_id: UUID, config_id: UUID, fact_id: UUID) -> None:
        del source_id, config_id, fact_id

    def record_discovery(self, source_id: UUID, config_id: UUID, fact_id: UUID) -> None:
        from datetime import datetime

        self.values[(source_id, config_id)] = PublishFact(
            source_id,
            config_id,
            UUID(int=11),
            fact_id,
            True,
            True,
            datetime.now(UTC),
        )

    def get_publish_fact(self, source_id: UUID, config_id: UUID) -> PublishFact | None:
        return self.values.get((source_id, config_id))


def _service() -> tuple[DemoManagementService, object, _Adapter, _PublishFacts]:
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
    adapter = _Adapter()
    facts = _PublishFacts()
    return DemoManagementService(container, settings, adapter, facts), container, adapter, facts


def test_service_uses_m01_and_server_side_credential() -> None:
    service, container, adapter, _ = _service()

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
    assert adapter.connection_info["password"] == "server-secret"  # noqa: S105
    assert "password" not in created


def test_service_normalizes_real_column_rows_into_schema_tree() -> None:
    service, _, adapter, _ = _service()

    result = service.discover_source(SOURCE_ID)

    assert adapter.schemas == ("public",)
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
    }


def test_publish_requires_real_validation_and_discovery_then_uses_m01() -> None:
    service, container, _, facts = _service()

    before = service.publication_status(SOURCE_ID)
    service.validate_source(SOURCE_ID)
    service.discover_source(SOURCE_ID)
    ready = service.publication_status(SOURCE_ID)
    receipt = service.publish_source(SOURCE_ID, idempotency_key="publish-1")

    assert before["can_publish"] is False
    assert before["failed_gates"] == ["VALIDATION_REQUIRED", "DISCOVERY_REQUIRED"]
    assert ready["can_publish"] is True
    assert facts.values
    assert container.publish_config_version.calls
    assert receipt["status"] == "PUBLISHED"
    assert receipt["published_config_version"] == 1


def test_prepare_demo_data_repairs_missing_business_owner_idempotently() -> None:
    service, container, _, _ = _service()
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
