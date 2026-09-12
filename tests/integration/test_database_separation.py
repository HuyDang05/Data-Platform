"""Real operational/CRM resource and schema separation acceptance tests."""

from __future__ import annotations

import json

import pytest
from scripts.dev import (
    bootstrap_environment,
    collect_doctor_report,
    collect_resource_diagnostics,
    compose_inventory,
    write_database_evidence,
)

from integration.smoke_support import docker_enabled, service_database_lines, smoke_config


@pytest.mark.integration
@pytest.mark.skipif(not docker_enabled(), reason="set RUN_F000_DOCKER_TESTS=1")
def test_operational_and_crm_have_independent_resources_and_migration_scope() -> None:
    config = smoke_config()
    try:
        result = bootstrap_environment(config, report=collect_doctor_report(config))
        inventory = compose_inventory(config)
        diagnostics = collect_resource_diagnostics(config, inventory=inventory)

        operational_schemas = service_database_lines(
            config,
            "operational-db",
            config.operational_database,
            "platform_app",
            "SELECT schema_name FROM information_schema.schemata ORDER BY schema_name",
        )
        crm_schemas = service_database_lines(
            config,
            "crm-db",
            config.crm_database,
            "crm_app",
            "SELECT schema_name FROM information_schema.schemata ORDER BY schema_name",
        )
        crm_relations = service_database_lines(
            config,
            "crm-db",
            config.crm_database,
            "crm_app",
            "SELECT table_schema || '.' || table_name FROM information_schema.tables "
            "WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1",
        )
        operational_head = service_database_lines(
            config,
            "operational-db",
            config.operational_database,
            "platform_app",
            "SELECT version_num FROM public.alembic_version_foundation",
        )
        crm_has_no_migration_table = service_database_lines(
            config,
            "crm-db",
            config.crm_database,
            "crm_app",
            "SELECT to_regclass('public.alembic_version_foundation') IS NULL",
        )

        assert config.operational_identity.canonical != config.crm_identity.canonical
        assert config.operational_user != config.crm_user
        assert {name for name in inventory.volume_names if name.endswith("operational-data")}
        assert {name for name in inventory.volume_names if name.endswith("crm-data")}
        assert (
            config.secret_fingerprints()["operational-password"]
            != config.secret_fingerprints()["crm-password"]
        )
        assert "platform_core" in operational_schemas
        assert operational_head == ["f000_0001"]
        assert "platform_core" not in crm_schemas
        assert crm_has_no_migration_table == ["t"]
        assert crm_relations == []
        assert diagnostics["crm_demo"]["provisioning_status"] == "running"
        assert diagnostics["crm_demo"]["source_connection_tested"] is False
        assert diagnostics["crm_demo"]["platform_migration_allowed"] is False

        evidence = write_database_evidence(
            config,
            source_revision=result.build.source_revision,
            operational_schemas=operational_schemas,
            crm_schemas=crm_schemas,
            crm_relations=crm_relations,
            operational_head=operational_head,
            crm_has_no_migration_table=crm_has_no_migration_table == ["t"],
        )
        payload = json.loads(evidence.read_text(encoding="utf-8"))
        assert payload["acceptance"]["separate_canonical_identities"] is True
        assert payload["acceptance"]["crm_has_no_platform_schema"] is True
        assert payload["acceptance"]["crm_has_no_registration_or_seed"] is True
    finally:
        config.orchestrator.destroy_test_resources()
