"""Positive and negative behavior tests for the unified F000 quality gates."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from scripts.check_architecture import check_paths
from scripts.dev import _normalize_repository_path, scan_secret_paths, validate_environment_file
from scripts.verify_contracts import ContractViolation, verify_openapi, verify_queue_schema

FIXTURES = Path("tests/gate_fixtures")


def test_secret_baseline_paths_are_portable_across_host_operating_systems() -> None:
    assert _normalize_repository_path(r"specs\001-project-bootstrap\spec.md") == (
        "specs/001-project-bootstrap/spec.md"
    )


def _probe(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603 - fixed local interpreter and test-owned arguments
        [sys.executable, *arguments],
        check=False,
        env={**os.environ, "RUN_F000_NEGATIVE_GATE": "1"},
        text=True,
        capture_output=True,
        timeout=60,
    )


@pytest.mark.integration
def test_python_format_lint_type_and_test_fixtures_fail_the_expected_gate() -> None:
    probes = {
        "format": _probe(
            "-m", "ruff", "format", "--check", "--isolated", str(FIXTURES / "python/bad_format.py")
        ),
        "lint": _probe("-m", "ruff", "check", "--isolated", str(FIXTURES / "python/bad_lint.py")),
        "type": _probe(
            "-m",
            "mypy",
            "--strict",
            "--follow-imports=skip",
            "--exclude=^$",
            str(FIXTURES / "python/bad_type.py"),
        ),
        "test": _probe(
            "-m",
            "pytest",
            "-q",
            "--no-cov",
            str(FIXTURES / "python/failing_test.py"),
        ),
    }

    assert {name for name, result in probes.items() if result.returncode != 0} == set(probes)


@pytest.mark.integration
def test_contract_and_configuration_fixtures_fail_without_mutating_runtime() -> None:
    with pytest.raises(ContractViolation, match="paths differ"):
        verify_openapi(FIXTURES / "contracts/bad-openapi.yaml")
    with pytest.raises(ContractViolation, match="invalid JSON Schema"):
        verify_queue_schema(FIXTURES / "contracts/bad-smoke-task.schema.json")
    with pytest.raises(ValueError, match="finite positive number"):
        validate_environment_file(FIXTURES / "config/bad.env")


@pytest.mark.integration
def test_secret_and_architecture_canaries_are_detected_without_value_disclosure() -> None:
    secret_path = FIXTURES / "security/canary.env"
    secret_value = secret_path.read_text(encoding="utf-8").split("=", 1)[1].strip()
    report = scan_secret_paths((secret_path,))

    assert report.finding_count >= 1
    serialized = json.dumps(report.as_dict(), sort_keys=True)
    assert secret_value not in serialized
    assert report.paths == (secret_path.as_posix(),)

    violations = check_paths((FIXTURES / "architecture/bad_import.py",))
    assert [(item.rule, item.imported_module) for item in violations] == [
        ("ARCH003_COMPOSITION_ROOT_IS_ENTRYPOINT", "data_platform.bootstrap")
    ]


@pytest.mark.integration
def test_real_source_passes_contract_architecture_and_secret_gates() -> None:
    operations, schemas = verify_openapi()
    queue_examples = verify_queue_schema()
    architecture = check_paths((Path("src/data_platform"),))

    assert (operations, schemas, queue_examples) == (3, 10, 1)
    assert architecture == ()
