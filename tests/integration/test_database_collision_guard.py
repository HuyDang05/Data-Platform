"""AC-024 proof that identity collisions fail before filesystem or Docker mutation."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from scripts.dev import (
    PreconditionFailed,
    ProfileConfig,
    ToolchainVersions,
    bootstrap_environment,
    collect_resource_diagnostics,
    evaluate_preconditions,
)


@pytest.mark.integration
def test_canonical_collision_is_rejected_before_any_mutation(tmp_path: Path) -> None:
    original = ProfileConfig.for_profile(
        "test",
        run_id="databasecollision0001",
        api_port=65431,
        project_root=tmp_path,
    )
    collision = replace(
        original,
        crm_host="OPERATIONAL-DB.",
        crm_port=original.operational_port,
        crm_database=original.operational_database.upper(),
    )
    report = evaluate_preconditions(
        collision,
        ToolchainVersions(
            python="3.12.11",
            uv="0.12.7",
            docker="29.7.2",
            compose="2.40.3",
            docker_ready=True,
        ),
        port_available=True,
        project_api_running=False,
        app_image_cached=True,
    )
    calls: list[tuple[str, ...]] = []

    assert report.check("resource_identity").code == "IDENTITY_COLLISION"
    with pytest.raises(PreconditionFailed):
        bootstrap_environment(
            collision,
            report=report,
            command_runner=lambda args, **_: calls.append(tuple(args)),
        )

    assert calls == []
    assert not collision.secret_root.exists()
    assert not collision.manifest_path.exists()


@pytest.mark.integration
def test_diagnostics_allow_same_database_label_on_distinct_hosts(tmp_path: Path) -> None:
    config = ProfileConfig.for_profile(
        "test",
        run_id="databasedistinct0001",
        api_port=65432,
        project_root=tmp_path,
    )
    same_label = replace(config, crm_database=config.operational_database)

    diagnostics = collect_resource_diagnostics(same_label)

    assert diagnostics["operational"]["identity"] != diagnostics["crm_demo"]["identity"]
    assert diagnostics["crm_demo"]["provisioning_status"] == "configured"
    assert diagnostics["crm_demo"]["source_connection_tested"] is False
    assert "password" not in repr(diagnostics).lower()
