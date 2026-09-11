"""Precondition and no-mutation tests for the F000 bootstrap workflow."""

from __future__ import annotations

import os
import stat
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pytest
from scripts.dev import (
    DoctorReport,
    PreconditionFailed,
    ProfileConfig,
    ToolchainVersions,
    bootstrap_environment,
    ensure_runtime_secrets,
    evaluate_preconditions,
)


def _config(tmp_path: Path, *, api_port: int = 8000) -> ProfileConfig:
    return ProfileConfig.for_profile(
        "test",
        run_id="12345678-1234-4234-8234-123456789abc",
        api_port=api_port,
        project_root=tmp_path,
    )


def _valid_versions() -> ToolchainVersions:
    return ToolchainVersions(
        python="3.12.11",
        uv="0.12.7",
        docker="29.7.2",
        compose="2.40.3",
        docker_ready=True,
    )


@pytest.mark.integration
def test_missing_required_tool_fails_with_remediation(tmp_path: Path) -> None:
    versions = _valid_versions()
    versions = replace(versions, docker=None)

    report = evaluate_preconditions(
        _config(tmp_path),
        versions,
        port_available=True,
        project_api_running=False,
        app_image_cached=False,
    )

    assert report.ok is False
    assert report.check("docker").code == "TOOL_MISSING"
    assert "install" in report.check("docker").remediation.lower()


@pytest.mark.integration
@pytest.mark.parametrize(
    ("field", "actual", "expected"),
    [("python", "3.10.10", "3.12.11"), ("uv", "0.10.9", "0.12.7")],
)
def test_invalid_pinned_version_fails(
    tmp_path: Path, field: str, actual: str, expected: str
) -> None:
    versions = (
        replace(_valid_versions(), python=actual)
        if field == "python"
        else replace(_valid_versions(), uv=actual)
    )
    report = evaluate_preconditions(
        _config(tmp_path),
        versions,
        port_available=True,
        project_api_running=False,
        app_image_cached=False,
    )

    assert report.check(field).code == "VERSION_MISMATCH"
    assert expected in report.check(field).remediation


@pytest.mark.integration
def test_occupied_port_fails_without_claiming_other_process(tmp_path: Path) -> None:
    report = evaluate_preconditions(
        _config(tmp_path, api_port=8765),
        _valid_versions(),
        port_available=False,
        project_api_running=False,
        app_image_cached=True,
    )

    assert report.check("api_port").code == "PORT_OCCUPIED"
    assert "8765" in report.check("api_port").message
    assert "kill" not in report.check("api_port").remediation.lower()


@pytest.mark.integration
def test_failed_doctor_prevents_all_bootstrap_mutation(tmp_path: Path) -> None:
    config = _config(tmp_path)
    report = DoctorReport.failed("python", "VERSION_MISMATCH", "Wrong Python", "Use 3.12.11")
    calls: list[Sequence[str]] = []

    with pytest.raises(PreconditionFailed):
        bootstrap_environment(
            config, report=report, command_runner=lambda args, **_: calls.append(args)
        )

    assert calls == []
    assert not config.secret_root.exists()
    assert not config.manifest_path.exists()


@pytest.mark.integration
@pytest.mark.skipif(os.name == "nt", reason="POSIX permission assertion")
def test_runtime_secret_files_are_container_readable_inside_private_directory(
    tmp_path: Path,
) -> None:
    config = _config(tmp_path)

    ensure_runtime_secrets(config)

    assert stat.S_IMODE(config.secret_root.stat().st_mode) == 0o700
    assert {stat.S_IMODE(path.stat().st_mode) for path in config.secret_root.iterdir()} == {0o644}
