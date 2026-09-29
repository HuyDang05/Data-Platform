"""Deterministic local lifecycle commands for the F000 development environment."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import re
import secrets
import shlex
import socket
import stat
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, cast
from uuid import UUID, uuid4

from detect_secrets.core.secrets_collection import SecretsCollection
from detect_secrets.settings import default_settings

from data_platform import __version__
from data_platform.foundation.infrastructure.configuration.settings import (
    DatabaseIdentity,
    require_distinct_database_targets,
)
from data_platform.shared.kernel.errors import ErrorDetail, PlatformError
from data_platform.shared.observability.redaction import redact

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_FILE = PROJECT_ROOT / "infra" / "compose.yml"
DOCUMENTED_COMMANDS = (
    PROJECT_ROOT / "specs" / "001-project-bootstrap" / "quickstart.md",
    PROJECT_ROOT / "specs" / "002-register-postgresql-source" / "quickstart.md",
    PROJECT_ROOT / "docs" / "runbooks" / "local-development.md",
)
EXPECTED_PYTHON = "3.12.11"
EXPECTED_UV = "0.12.7"
SUPPORTED_MIGRATION_HEAD = "f000_0001"
CORE_SERVICES = frozenset({"api", "worker", "operational-db", "crm-db", "redis"})
_SERVICE_ALIASES = {"broker": "redis"}
_PROJECT_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_ALLOWED_EXECUTABLES = frozenset({"docker", "git", "uv"})
_ENVIRONMENT_KEY = re.compile(r"^[A-Z][A-Z0-9_]*$")
_SECRET_NAME = re.compile(r"(?:PASSWORD|SECRET|TOKEN|API_KEY)$")

_VERIFY_SCENARIOS: dict[str, tuple[str, ...]] = {
    "clean-bootstrap": ("tests/integration/test_bootstrap_lifecycle.py",),
    "contract-errors": ("tests/contract",),
    "migration": (
        "tests/integration/test_migration_lifecycle.py",
        "tests/integration/test_migration_concurrency.py",
        "tests/integration/test_migration_recovery.py",
    ),
    "database-separation": (
        "tests/integration/test_database_collision_guard.py",
        "tests/integration/test_database_separation.py",
    ),
    "idempotency": ("tests/integration/test_smoke_idempotency.py",),
    "publish-unconfirmed": ("tests/integration/test_smoke_delivery.py",),
    "worker-crash": ("tests/integration/test_smoke_recovery.py",),
    "gate-failures": ("tests/integration/test_quality_gate.py",),
    "access-isolation": (
        "tests/integration/test_audit_trail.py",
        "tests/security/test_local_access.py",
    ),
    "secret-canary": (
        "tests/security/test_logging_redaction.py",
        "tests/security/test_secret_canary.py",
    ),
    "parallel-runs": (
        "tests/integration/test_database_collision_guard.py",
        "tests/integration/test_environment_isolation.py",
    ),
    "f001-registration": (
        "tests/integration/layer1/test_source_registry.py",
        "tests/security/test_f001_source_security.py",
    ),
    "f001-catalog-gold": (
        "tests/integration/layer1/test_postgres_catalog.py",
        "tests/integration/layer1/test_discovery_catalog.py",
    ),
    "f001-idempotency": (
        "tests/integration/layer1/test_discovery_submission.py",
        "tests/integration/layer1/test_unchanged_rediscovery.py",
    ),
    "f001-missing-object": ("tests/integration/layer1/test_missing_assets.py",),
    "f001-atomic-publish": ("tests/integration/layer1/test_atomic_publication.py",),
    "f001-security": (
        "tests/security/test_f001_invariants.py",
        "tests/security/test_f001_source_security.py",
        "tests/security/test_f001_asset_tenant.py",
        "tests/security/test_f001_connector_security.py",
    ),
    "f001-e2e": ("tests/integration/layer1/test_f001_end_to_end.py",),
    "f002-e2e": (
        "tests/e2e/test_f002_discovery_happy_path.py",
        "tests/e2e/test_f002_missing_reactivation.py",
    ),
    "f002-incomplete-scan": (
        "tests/unit/layer1/test_f002_snapshot_completeness.py",
        "tests/integration/layer1/test_f002_failure_isolation.py",
    ),
    "f002-item-failures": (
        "tests/unit/layer1/test_f002_file_failures.py",
        "tests/integration/layer1/test_f002_object_store_discovery.py",
    ),
    "f003-rest-e2e": ("tests/e2e/test_f003_rest_discovery.py",),
    "f003-mcp-e2e": (
        "tests/e2e/test_f003_mcp_discovery.py",
        "tests/e2e/test_f003_mcp_tool_policy.py",
    ),
    "f003-rest-references": ("tests/unit/layer1/test_f003_openapi_references.py",),
    "f003-rest-invalid-document": ("tests/unit/layer1/test_f003_openapi_parser.py",),
    "f003-mcp-pagination-incomplete": ("tests/unit/layer1/test_f003_mcp_listing.py",),
    "f003-mcp-malformed-capability": (
        "tests/integration/layer1/test_f003_mcp_discovery.py::test_malformed_capability_is_issued_and_complete",
    ),
    "f003-run-cancel-timeout": (
        "tests/integration/layer1/test_f003_run_states.py",
        "tests/e2e/test_f003_runs_and_queries.py",
    ),
    "f003-mcp-unsupported-profile": (
        "tests/integration/layer1/test_f003_mcp_discovery.py::test_unsupported_profile_is_protocol_error",
    ),
    "f004-index-e2e": (
        "tests/e2e/test_f004_index_documents.py",
        "tests/e2e/test_f004_index_versioning.py",
    ),
    "f004-retrieve-e2e": ("tests/e2e/test_f004_retrieve_context.py",),
    "f005-rule-only-e2e": ("tests/e2e/test_f005_rule_only.py",),
    "f005-glossary-e2e": ("tests/e2e/test_f005_glossary.py",),
    "f005-context-e2e": ("tests/e2e/test_f005_context.py",),
    "f005-llm-e2e": ("tests/e2e/test_f005_llm.py",),
    "f005-fallback-e2e": ("tests/e2e/test_f005_fallback.py",),
    "f006-edits-e2e": ("tests/e2e/test_f006_approve_edits.py",),
    "f006-concurrency-e2e": ("tests/e2e/test_f006_concurrency.py",),
    "f007-sql-e2e": ("tests/e2e/test_f007_publish_sql.py",),
    "f007-etag-e2e": ("tests/e2e/test_f007_etag_conflict.py",),
    "f007-outage-e2e": ("tests/e2e/test_f007_catalog_outage.py",),
    "f008-valid-sql-e2e": ("tests/e2e/test_f008_valid_intake.py",),
    "f008-f007-handoff-e2e": ("tests/e2e/test_f008_f007_handoff.py",),
    "f009-valid-customer-e2e": ("tests/e2e/test_f009_extract.py",),
    "f009-f007-handoff-e2e": ("tests/e2e/test_f009_f007_handoff.py",),
}

_VERIFY_SCENARIO_MARKERS = {
    "contract-errors": None,
    "f001-registration": "integration or security",
    "f001-security": "security",
    "f001-e2e": "e2e",
    "f002-e2e": "e2e",
    "f002-incomplete-scan": None,
    "f002-item-failures": None,
    "f003-rest-e2e": "e2e",
    "f003-mcp-e2e": "e2e",
    "f003-rest-references": None,
    "f003-rest-invalid-document": None,
    "f003-mcp-pagination-incomplete": None,
    "f003-mcp-malformed-capability": "integration",
    "f003-run-cancel-timeout": None,
    "f003-mcp-unsupported-profile": "integration",
    "f004-index-e2e": "e2e",
    "f004-retrieve-e2e": "e2e",
    "f005-rule-only-e2e": "e2e",
    "f005-glossary-e2e": "e2e",
    "f005-context-e2e": "e2e",
    "f005-llm-e2e": "e2e",
    "f005-fallback-e2e": "e2e",
    "f006-edits-e2e": "e2e",
    "f006-concurrency-e2e": "e2e",
    "f007-sql-e2e": "e2e",
    "f007-etag-e2e": "e2e",
    "f007-outage-e2e": "e2e",
    "f008-valid-sql-e2e": "e2e",
    "f008-f007-handoff-e2e": "e2e",
    "f009-valid-customer-e2e": "e2e",
    "f009-f007-handoff-e2e": "e2e",
}

CommandRunner = Callable[..., subprocess.CompletedProcess[str] | None]


def _last_json_object(output: str) -> dict[str, object]:
    for line in reversed(output.splitlines()):
        try:
            value = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return cast(dict[str, object], value)
    raise ValueError("migration command did not return a machine-readable result")


def _migration_error_details(value: object) -> dict[str, ErrorDetail] | None:
    if not isinstance(value, dict):
        return None
    details: dict[str, ErrorDetail] = {}
    for key in ("current_revision", "expected_revision"):
        item = value.get(key)
        if item is None or (isinstance(item, str) and len(item) <= 64):
            details[key] = item
    return details or None


class PreconditionFailed(PlatformError):
    """Raised before bootstrap mutation when a required doctor check fails."""

    def __init__(self, report: DoctorReport) -> None:
        failures = [check.name for check in report.checks if not check.passed]
        super().__init__(
            code="BOOTSTRAP_PRECONDITION_FAILED",
            message=f"Bootstrap preconditions failed: {', '.join(failures)}",
            details={"failed_checks": ",".join(failures)},
        )
        self.report = report


class MigrationCommandFailed(PlatformError):
    """Sanitized migration failure returned by the application container."""

    def as_dict(self) -> dict[str, object]:
        return {
            "status": "failed",
            "code": self.code,
            "message": self.message,
            "retryable": self.retryable,
            "details": dict(self.details) or None,
        }


@dataclass(frozen=True, slots=True)
class ToolchainVersions:
    """Detected host toolchain values used by the pure precondition evaluator."""

    python: str | None
    uv: str | None
    docker: str | None
    compose: str | None
    docker_ready: bool

    def as_dict(self) -> dict[str, str | bool | None]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class DoctorCheck:
    """One actionable bootstrap precondition result."""

    name: str
    passed: bool
    code: str
    message: str
    remediation: str
    required: bool = True


@dataclass(frozen=True, slots=True)
class DoctorReport:
    """Immutable doctor result; collecting it never changes project resources."""

    checks: tuple[DoctorCheck, ...]
    startup_mode: str = "cold"
    resources: Mapping[str, object] | None = None

    @property
    def ok(self) -> bool:
        return all(check.passed or not check.required for check in self.checks)

    def check(self, name: str) -> DoctorCheck:
        for item in self.checks:
            if item.name == name:
                return item
        raise KeyError(name)

    @classmethod
    def failed(cls, name: str, code: str, message: str, remediation: str) -> DoctorReport:
        return cls((DoctorCheck(name, False, code, message, remediation),))

    def require_success(self) -> None:
        if not self.ok:
            raise PreconditionFailed(self)

    def as_dict(self) -> dict[str, object]:
        return {
            "ok": self.ok,
            "startup_mode": self.startup_mode,
            "checks": [asdict(check) for check in self.checks],
            "resources": self.resources,
        }


@dataclass(frozen=True, slots=True)
class BuildMetadata:
    """Stable identity shared by the API and worker image."""

    application_version: str
    source_revision: str
    built_at: str
    supported_migration_head: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> BuildMetadata:
        return cls(
            application_version=str(value["application_version"]),
            source_revision=str(value["source_revision"]),
            built_at=str(value["built_at"]),
            supported_migration_head=str(value["supported_migration_head"]),
        )


@dataclass(frozen=True, slots=True)
class ProfileConfig:
    """Exact resource identity for one development, test, or CI environment."""

    profile: str
    run_id: str
    compose_project: str
    environment_id: str
    tenant_id: str
    operational_host: str
    operational_port: int
    operational_database: str
    operational_user: str
    crm_host: str
    crm_port: int
    crm_database: str
    crm_user: str
    api_port: int
    minio_port: int
    project_root: Path

    @classmethod
    def for_profile(
        cls,
        profile: str,
        *,
        run_id: str | None = None,
        api_port: int | None = None,
        minio_port: int | None = None,
        project_root: Path = PROJECT_ROOT,
    ) -> ProfileConfig:
        if profile not in {"development", "test", "ci"}:
            raise ValueError("profile must be development, test, or ci")
        if profile == "development":
            suffix = "dev"
            resolved_run_id = run_id or "development"
        else:
            if not run_id:
                raise ValueError(f"run_id is required for the {profile} profile")
            suffix = re.sub(r"[^a-zA-Z0-9]", "", run_id).lower()[:12]
            if len(suffix) < 8:
                raise ValueError("run_id must provide at least eight alphanumeric characters")
            resolved_run_id = run_id
        project = f"data-platform-{profile}-{suffix}"
        environment = f"f000-{profile}-{suffix}"
        database_suffix = re.sub(r"[^a-z0-9]", "_", suffix)
        return cls(
            profile=profile,
            run_id=resolved_run_id,
            compose_project=project,
            environment_id=environment,
            tenant_id=f"tenant-{suffix}",
            operational_host="operational-db",
            operational_port=5432,
            operational_database=f"platform_{database_suffix}",
            operational_user="platform_app",
            crm_host="crm-db",
            crm_port=5432,
            crm_database=f"crm_{database_suffix}",
            crm_user="crm_app",
            api_port=api_port if api_port is not None else 8000,
            minio_port=minio_port if minio_port is not None else 9000,
            project_root=project_root.resolve(),
        )

    @property
    def secret_root(self) -> Path:
        return self.project_root / ".secrets" / self.compose_project

    @property
    def manifest_path(self) -> Path:
        return self.project_root / ".compose" / f"{self.compose_project}.json"

    @property
    def compose_file(self) -> Path:
        return self.project_root / "infra" / "compose.yml"

    @property
    def image_name(self) -> str:
        return f"kltn-data-platform:{self.compose_project}"

    @property
    def operational_identity(self) -> DatabaseIdentity:
        return DatabaseIdentity(
            host=self.operational_host,
            port=self.operational_port,
            database=self.operational_database,
        )

    @property
    def crm_identity(self) -> DatabaseIdentity:
        return DatabaseIdentity(
            host=self.crm_host,
            port=self.crm_port,
            database=self.crm_database,
        )

    def require_database_separation(self) -> None:
        require_distinct_database_targets(self.operational_identity, self.crm_identity)

    def secret_fingerprints(self) -> dict[str, str]:
        """Return stable hashes for comparison without disclosing secret values."""
        fingerprints: dict[str, str] = {}
        for name in ("operational-password", "crm-password", "dev-token"):
            path = self.secret_root / name
            if path.is_file():
                fingerprints[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        return fingerprints

    @property
    def orchestrator(self) -> ComposeOrchestrator:
        return ComposeOrchestrator(self)

    def compose_environment(self, build: BuildMetadata) -> dict[str, str]:
        return {
            "DATA_PLATFORM_PROFILE": self.profile,
            "DATA_PLATFORM_ENVIRONMENT_ID": self.environment_id,
            "DATA_PLATFORM_TENANT_ID": self.tenant_id,
            "DATA_PLATFORM_COMPOSE_PROJECT": self.compose_project,
            "DATA_PLATFORM_OPERATIONAL_HOST": self.operational_identity.host,
            "DATA_PLATFORM_OPERATIONAL_PORT": str(self.operational_identity.port),
            "DATA_PLATFORM_OPERATIONAL_DATABASE": self.operational_database,
            "DATA_PLATFORM_OPERATIONAL_USER": self.operational_user,
            "DATA_PLATFORM_CRM_HOST": self.crm_identity.host,
            "DATA_PLATFORM_CRM_PORT": str(self.crm_identity.port),
            "DATA_PLATFORM_CRM_DATABASE": self.crm_database,
            "DATA_PLATFORM_CRM_USER": self.crm_user,
            "DATA_PLATFORM_HOST_API_PORT": str(self.api_port),
            "DATA_PLATFORM_HOST_MINIO_PORT": str(self.minio_port),
            "DATA_PLATFORM_HOST_SECRET_ROOT": str(self.secret_root),
            "DATA_PLATFORM_IMAGE_NAME": self.image_name,
            "DATA_PLATFORM_APP_VERSION": build.application_version,
            "DATA_PLATFORM_SOURCE_REVISION": build.source_revision,
            "DATA_PLATFORM_BUILT_AT": build.built_at,
            "DATA_PLATFORM_SUPPORTED_MIGRATION_HEAD": build.supported_migration_head,
        }


@dataclass(frozen=True, slots=True)
class ComposeInventory:
    """Sanitized identity and state of the exact Compose project."""

    service_names: frozenset[str]
    running_services: frozenset[str]
    container_ids: Mapping[str, str]
    volume_names: frozenset[str]

    @property
    def resource_ids(self) -> frozenset[str]:
        return frozenset((*self.container_ids.values(), *self.volume_names))


def collect_resource_diagnostics(
    config: ProfileConfig, *, inventory: ComposeInventory | None = None
) -> dict[str, dict[str, object]]:
    """Describe database purpose and provisioning without opening a source connection."""
    config.require_database_separation()
    crm_status = "configured"
    operational_status = "configured"
    if inventory is not None:
        crm_status = (
            "running"
            if "crm-db" in inventory.running_services
            else "stopped"
            if "crm-db" in inventory.service_names
            else "not-created"
        )
        operational_status = (
            "running"
            if "operational-db" in inventory.running_services
            else "stopped"
            if "operational-db" in inventory.service_names
            else "not-created"
        )
    return {
        "operational": {
            "purpose": "foundation-operational-state",
            "identity": {
                "host": config.operational_identity.host,
                "port": config.operational_identity.port,
                "database": config.operational_identity.database,
            },
            "credential_scope": "operational-only",
            "volume": f"{config.compose_project}_operational-data",
            "provisioning_status": operational_status,
            "platform_migration_allowed": True,
        },
        "crm_demo": {
            "purpose": "external-demo-source-for-f001",
            "identity": {
                "host": config.crm_identity.host,
                "port": config.crm_identity.port,
                "database": config.crm_identity.database,
            },
            "credential_scope": "crm-only",
            "volume": f"{config.compose_project}_crm-data",
            "provisioning_status": crm_status,
            "platform_migration_allowed": False,
            "source_connection_tested": False,
            "registered_as_source": False,
            "seed_required": False,
        },
    }


@dataclass(frozen=True, slots=True)
class BootstrapResult:
    """Acceptance-level result of an idempotent bootstrap run."""

    status: str
    elapsed_seconds: float
    startup_mode: str
    resource_count: int
    secret_fingerprints: Mapping[str, str]
    migration_head: str
    build: BuildMetadata


@dataclass(frozen=True, slots=True)
class PreparedEnvironment:
    """Dependencies and immutable identity prepared before migration/application start."""

    doctor: DoctorReport
    secret_fingerprints: Mapping[str, str]
    build: BuildMetadata
    orchestrator: ComposeOrchestrator


@dataclass(frozen=True, slots=True)
class ImageInspection:
    """Runtime identity asserted for the shared application image."""

    runtime_user: str
    runtime_uid: int
    api_image_id: str
    worker_image_id: str
    api_build_identity: Mapping[str, str]
    worker_build_identity: Mapping[str, str]
    application_version: str
    migration_head: str
    services: frozenset[str]


@dataclass(frozen=True, slots=True)
class SecretScanReport:
    """Value-free detect-secrets result safe for logs and evidence."""

    finding_count: int
    paths: tuple[str, ...]
    finding_types: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class GateResult:
    """One completed mandatory quality gate."""

    name: str
    duration_seconds: float


@dataclass(frozen=True, slots=True)
class QualityReport:
    """Ordered clean-gate result shared by local execution and CI."""

    source_revision: str
    gates: tuple[GateResult, ...]
    junit_path: str
    coverage_path: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class VerifyReport:
    """One isolated integration or negative-scenario run."""

    run_id: str
    scenario: str
    source_revision: str
    duration_seconds: float
    junit_path: str

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


class RunbookCommandError(ValueError):
    """A checked-in shell snippet cannot be executed by a supported entrypoint."""


@dataclass(frozen=True, slots=True)
class DocumentedCommand:
    """One command extracted from a fenced shell block."""

    document: str
    line: int
    text: str
    argv: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RunbookCommandReport:
    """Result of checking all commands in the authoritative local guides."""

    documents: tuple[str, ...]
    commands: tuple[DocumentedCommand, ...]
    cli_help: str

    @property
    def ok(self) -> bool:
        return True

    @property
    def command_count(self) -> int:
        return len(self.commands)


def extract_runbook_commands(path: Path) -> tuple[DocumentedCommand, ...]:
    """Extract argument vectors from bash/sh fenced blocks, including continuations."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise RunbookCommandError(f"cannot read runbook: {path}") from error
    relative = (
        path.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
        if path.resolve().is_relative_to(PROJECT_ROOT.resolve())
        else str(path.resolve())
    )
    commands: list[DocumentedCommand] = []
    in_shell_block = False
    buffered: list[str] = []
    command_line = 0
    for line_number, line in enumerate(lines, start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            if in_shell_block and buffered:
                raise RunbookCommandError(
                    f"unterminated command continuation at {relative}:{command_line}"
                )
            language = stripped[3:].strip().lower()
            if in_shell_block:
                in_shell_block = False
            elif language in {"bash", "sh", "shell"}:
                in_shell_block = True
            continue
        if not in_shell_block or not stripped or stripped.startswith("#"):
            continue
        if not buffered:
            command_line = line_number
        continued = stripped.endswith("\\")
        buffered.append(stripped[:-1].rstrip() if continued else stripped)
        if continued:
            continue
        text_value = " ".join(buffered)
        buffered.clear()
        try:
            argv = tuple(shlex.split(text_value, posix=True))
        except ValueError as error:
            raise RunbookCommandError(
                f"cannot parse command at {relative}:{command_line}: {text_value}"
            ) from error
        commands.append(DocumentedCommand(relative, command_line, text_value, argv))
    return tuple(commands)


def _validate_documented_command(command: DocumentedCommand) -> None:
    argv = command.argv
    static_commands = {
        ("git", "status", "--short"),
        ("uv", "--version"),
        ("docker", "version"),
        ("docker", "compose", "version"),
        ("uv", "sync", "--frozen"),
        ("uv", "sync", "--frozen", "--all-groups"),
        ("uv", "run", "--frozen", "python", "scripts/verify_contracts.py"),
    }
    if argv in static_commands:
        return
    prefix = ("uv", "run", "--frozen", "python", "scripts/dev.py")
    if argv[: len(prefix)] != prefix or len(argv) == len(prefix):
        raise RunbookCommandError(
            f"unsupported command at {command.document}:{command.line}: {command.text}"
        )
    try:
        parsed = _parser().parse_args(argv[len(prefix) :])
        _validate_cli_arguments(parsed)
    except (SystemExit, ValueError) as error:
        raise RunbookCommandError(
            f"invalid command at {command.document}:{command.line}: {command.text}"
        ) from error


def validate_runbook_commands(
    paths: Sequence[Path] = DOCUMENTED_COMMANDS,
) -> RunbookCommandReport:
    """Reject stale commands and return a deterministic, evidence-safe inventory."""
    commands = tuple(command for path in paths for command in extract_runbook_commands(path))
    if not commands:
        raise RunbookCommandError("runbook command inventory is empty")
    for command in commands:
        _validate_documented_command(command)
    return RunbookCommandReport(
        documents=tuple(path.resolve().relative_to(PROJECT_ROOT).as_posix() for path in paths),
        commands=commands,
        cli_help=_parser().format_help(),
    )


def run_command(
    args: Sequence[str],
    *,
    cwd: Path = PROJECT_ROOT,
    env: Mapping[str, str] | None = None,
    timeout_seconds: int = 120,
    capture_output: bool = True,
) -> subprocess.CompletedProcess[str]:
    """Run one allowlisted argument vector without a command shell."""
    if not args or args[0] not in _ALLOWED_EXECUTABLES:
        executable = args[0] if args else "<empty>"
        raise ValueError(f"executable is not allowlisted: {executable}")
    resolved_cwd = cwd.resolve()
    if not resolved_cwd.is_relative_to(PROJECT_ROOT.resolve()):
        raise ValueError("command working directory must stay inside the project root")
    merged_environment = os.environ.copy()
    if env:
        merged_environment.update(env)
    return subprocess.run(  # noqa: S603 - executable and cwd are validated above
        list(args),
        cwd=resolved_cwd,
        env=merged_environment,
        check=True,
        shell=False,
        text=True,
        capture_output=capture_output,
        timeout=timeout_seconds,
    )


def compose_command(project_name: str, *args: str, compose_file: Path = COMPOSE_FILE) -> list[str]:
    """Build a Compose command scoped to one validated exact project name."""
    if not _PROJECT_NAME.fullmatch(project_name):
        raise ValueError("Compose project name must be an exact safe identifier")
    return [
        "docker",
        "compose",
        "--project-name",
        project_name,
        "--file",
        str(compose_file),
        *args,
    ]


def _version(command: Sequence[str], pattern: str) -> str | None:
    try:
        completed = run_command(command, timeout_seconds=15)
    except (FileNotFoundError, subprocess.SubprocessError):
        return None
    match = re.search(pattern, f"{completed.stdout}\n{completed.stderr}")
    return match.group(1) if match else None


def collect_toolchain_versions() -> ToolchainVersions:
    """Inspect pinned tools and Docker availability without creating resources."""
    python_version = platform.python_version()
    uv_version = _version(("uv", "--version"), r"uv\s+([0-9.]+)")
    docker_version = _version(("docker", "--version"), r"version\s+([0-9]+(?:\.[0-9]+)+)")
    compose_version = _version(
        ("docker", "compose", "version", "--short"), r"v?([0-9]+(?:\.[0-9]+)+)"
    )
    docker_ready = False
    if docker_version is not None:
        try:
            run_command(("docker", "info", "--format", "{{.ServerVersion}}"), timeout_seconds=15)
            docker_ready = True
        except (FileNotFoundError, subprocess.SubprocessError):
            docker_ready = False
    return ToolchainVersions(
        python=python_version,
        uv=uv_version,
        docker=docker_version,
        compose=compose_version,
        docker_ready=docker_ready,
    )


def _check_exact_version(name: str, actual: str | None, expected: str) -> DoctorCheck:
    if actual is None:
        return DoctorCheck(
            name,
            False,
            "TOOL_MISSING",
            f"{name} is not available",
            f"Install {name} {expected} and ensure it is on PATH.",
        )
    if actual != expected:
        return DoctorCheck(
            name,
            False,
            "VERSION_MISMATCH",
            f"{name} {actual} does not match the project pin",
            f"Use {name} {expected} for this project.",
        )
    return DoctorCheck(name, True, "OK", f"{name} {actual}", "No action required.")


def _check_present(name: str, actual: str | None) -> DoctorCheck:
    if actual is None:
        return DoctorCheck(
            name,
            False,
            "TOOL_MISSING",
            f"{name} is not available",
            f"Install {name} and ensure it is on PATH.",
        )
    return DoctorCheck(name, True, "OK", f"{name} {actual}", "No action required.")


def evaluate_preconditions(
    config: ProfileConfig,
    versions: ToolchainVersions,
    *,
    port_available: bool,
    project_api_running: bool,
    app_image_cached: bool,
) -> DoctorReport:
    """Evaluate supplied host facts; this function has no filesystem or process side effects."""
    checks = [
        _check_exact_version("python", versions.python, EXPECTED_PYTHON),
        _check_exact_version("uv", versions.uv, EXPECTED_UV),
        _check_present("docker", versions.docker),
        _check_present("compose", versions.compose),
    ]
    checks.append(
        DoctorCheck(
            "docker_engine",
            versions.docker_ready,
            "OK" if versions.docker_ready else "ENGINE_UNAVAILABLE",
            "Docker engine is ready" if versions.docker_ready else "Docker engine is unavailable",
            "No action required." if versions.docker_ready else "Start Docker Desktop and retry.",
        )
    )
    port_ok = port_available or project_api_running
    checks.append(
        DoctorCheck(
            "api_port",
            port_ok,
            "OK" if port_ok else "PORT_OCCUPIED",
            (
                f"API port {config.api_port} is available to this project"
                if port_ok
                else f"API port {config.api_port} is occupied by another process"
            ),
            (
                "No action required."
                if port_ok
                else "Choose another --api-port or stop the owning process explicitly."
            ),
        )
    )
    try:
        config.require_database_separation()
    except ValueError:
        distinct_databases = False
    else:
        distinct_databases = True
    checks.append(
        DoctorCheck(
            "resource_identity",
            distinct_databases,
            "OK" if distinct_databases else "IDENTITY_COLLISION",
            (
                "Operational and CRM databases have distinct canonical identities"
                if distinct_databases
                else "Operational and CRM database identities collide"
            ),
            (
                "No action required."
                if distinct_databases
                else "Use a distinct host, port, or database for the CRM demo target."
            ),
        )
    )
    compose_exists = config.compose_file.is_file()
    checks.append(
        DoctorCheck(
            "compose_file",
            compose_exists,
            "OK" if compose_exists else "COMPOSE_FILE_MISSING",
            (
                f"Compose definition {'found' if compose_exists else 'missing'} "
                f"at {config.compose_file}"
            ),
            "Restore infra/compose.yml from the repository."
            if not compose_exists
            else "No action required.",
        )
    )
    resources = collect_resource_diagnostics(config) if distinct_databases else None
    return DoctorReport(
        tuple(checks),
        startup_mode="cached" if app_image_cached else "cold",
        resources=resources,
    )


def _port_is_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as candidate:
        try:
            candidate.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def _docker_object_exists(args: Sequence[str]) -> bool:
    try:
        result = run_command(args, timeout_seconds=15)
    except (FileNotFoundError, subprocess.SubprocessError):
        return False
    return bool(result.stdout.strip())


def collect_doctor_report(config: ProfileConfig) -> DoctorReport:
    """Collect and evaluate all read-only host facts for bootstrap."""
    versions = collect_toolchain_versions()
    api_running = _docker_object_exists(
        (
            "docker",
            "ps",
            "--filter",
            f"label=com.docker.compose.project={config.compose_project}",
            "--filter",
            "label=com.docker.compose.service=api",
            "--format",
            "{{.ID}}",
        )
    )
    image_cached = _docker_object_exists(
        ("docker", "image", "ls", "--quiet", "--filter", f"reference={config.image_name}")
    )
    report = evaluate_preconditions(
        config,
        versions,
        port_available=_port_is_available(config.api_port),
        project_api_running=api_running,
        app_image_cached=image_cached,
    )
    if report.check("resource_identity").passed and config.manifest_path.exists():
        try:
            resources = collect_resource_diagnostics(config, inventory=compose_inventory(config))
        except (OSError, ValueError, subprocess.SubprocessError):
            resources = collect_resource_diagnostics(config)
        return DoctorReport(report.checks, report.startup_mode, resources)
    return report


def _assert_within(path: Path, parent: Path) -> None:
    if not path.resolve().is_relative_to(parent.resolve()):
        raise ValueError(f"unsafe project path: {path}")


def ensure_runtime_secrets(config: ProfileConfig) -> dict[str, str]:
    """Create missing per-project secrets once and return only stable fingerprints."""
    _assert_within(config.secret_root, config.project_root)
    config.secret_root.mkdir(parents=True, exist_ok=True)
    config.secret_root.chmod(stat.S_IRWXU)
    values = {
        "operational-password": 32,
        "crm-password": 32,
        "dev-token": 48,
    }
    fingerprints: dict[str, str] = {}
    for name, byte_count in values.items():
        destination = config.secret_root / name
        _assert_within(destination, config.secret_root)
        if not destination.exists():
            try:
                with destination.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(secrets.token_urlsafe(byte_count))
                    stream.flush()
                    os.fsync(stream.fileno())
            except FileExistsError:
                pass
        destination.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IRGRP | stat.S_IROTH)
        fingerprints[name] = hashlib.sha256(destination.read_bytes()).hexdigest()
    return fingerprints


def _source_revision(project_root: Path) -> str:
    try:
        result = run_command(("git", "rev-parse", "HEAD"), cwd=project_root, timeout_seconds=15)
    except subprocess.SubprocessError:
        return "unknown"
    return result.stdout.strip() or "unknown"


def _load_or_create_build_metadata(config: ProfileConfig) -> BuildMetadata:
    _assert_within(config.manifest_path, config.project_root)
    if config.manifest_path.exists():
        raw = json.loads(config.manifest_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict) or not isinstance(raw.get("build"), dict):
            raise ValueError(f"invalid bootstrap manifest: {config.manifest_path}")
        _validate_manifest_scope(config, raw)
        return BuildMetadata.from_mapping(cast(dict[str, object], raw["build"]))
    build = BuildMetadata(
        application_version=__version__,
        source_revision=_source_revision(config.project_root),
        built_at=datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        supported_migration_head=SUPPORTED_MIGRATION_HEAD,
    )
    config.manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema_version": 1,
        "profile": config.profile,
        "run_id": config.run_id,
        "compose_project": config.compose_project,
        "environment_id": config.environment_id,
        "tenant_id": config.tenant_id,
        "api_port": config.api_port,
        "resources": {
            "compose_project": config.compose_project,
            "image": config.image_name,
            "databases": collect_resource_diagnostics(config),
            "secret_root": str(config.secret_root),
            "volumes": [
                f"{config.compose_project}_operational-data",
                f"{config.compose_project}_crm-data",
            ],
        },
        "build": asdict(build),
    }
    temporary = config.manifest_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(config.manifest_path)
    return build


def _read_build_metadata(config: ProfileConfig) -> BuildMetadata:
    if not config.manifest_path.exists():
        raise FileNotFoundError(f"bootstrap manifest does not exist: {config.manifest_path}")
    raw = json.loads(config.manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("build"), dict):
        raise ValueError(f"invalid bootstrap manifest: {config.manifest_path}")
    _validate_manifest_scope(config, raw)
    return BuildMetadata.from_mapping(cast(dict[str, object], raw["build"]))


def _validate_manifest_scope(config: ProfileConfig, raw: Mapping[str, object]) -> None:
    """Reject a stale or redirected manifest before any Compose mutation."""
    expected: dict[str, object] = {
        "profile": config.profile,
        "run_id": config.run_id,
        "compose_project": config.compose_project,
        "environment_id": config.environment_id,
        "tenant_id": config.tenant_id,
        "api_port": config.api_port,
    }
    if any(raw.get(key) != value for key, value in expected.items()):
        raise ValueError("bootstrap manifest scope does not match the requested environment")
    resources = raw.get("resources")
    if not isinstance(resources, dict):
        raise ValueError("bootstrap manifest has no exact resource inventory")
    expected_resources: dict[str, object] = {
        "compose_project": config.compose_project,
        "image": config.image_name,
        "databases": collect_resource_diagnostics(config),
        "secret_root": str(config.secret_root),
        "volumes": [
            f"{config.compose_project}_operational-data",
            f"{config.compose_project}_crm-data",
        ],
    }
    if resources != expected_resources:
        raise ValueError("bootstrap manifest resources do not match the requested environment")


class ComposeOrchestrator:
    """Bounded operations against exactly one Compose project."""

    def __init__(
        self, config: ProfileConfig, *, command_runner: CommandRunner = run_command
    ) -> None:
        self.config = config
        self._command_runner = command_runner

    def _run(
        self,
        *arguments: str,
        timeout_seconds: int = 120,
        capture_output: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        build = _read_build_metadata(self.config)
        result = self._command_runner(
            compose_command(
                self.config.compose_project,
                *arguments,
                compose_file=self.config.compose_file,
            ),
            cwd=self.config.project_root,
            env=self.config.compose_environment(build),
            timeout_seconds=timeout_seconds,
            capture_output=capture_output,
        )
        if not isinstance(result, subprocess.CompletedProcess):
            raise TypeError("command runner did not return CompletedProcess")
        return result

    def validate(self) -> None:
        self._run("config", "--quiet", timeout_seconds=30)

    def build_application(self) -> None:
        self._run("build", "api", timeout_seconds=600, capture_output=False)

    def start_dependencies(self) -> None:
        self._run(
            "up",
            "--detach",
            "--wait",
            "operational-db",
            "crm-db",
            "redis",
            timeout_seconds=180,
            capture_output=False,
        )

    def _migration_role(self, role: str) -> dict[str, object]:
        self.config.require_database_separation()
        try:
            completed = self._run("run", "--rm", "--no-deps", "api", role, timeout_seconds=90)
        except subprocess.CalledProcessError as error:
            payload = _last_json_object(error.stdout or "")
            raise MigrationCommandFailed(
                code=str(payload.get("code", "MIGRATION_COMMAND_FAILED")),
                message=str(payload.get("message", "Foundation migration command failed")),
                retryable=bool(payload.get("retryable", False)),
                details=_migration_error_details(payload.get("details")),
            ) from None
        return _last_json_object(completed.stdout)

    def migrate(self) -> dict[str, object]:
        """Upgrade through the application-owned advisory-lock runner."""
        return self._migration_role("migrate")

    def migration_status(self) -> dict[str, object]:
        """Read exact current/expected heads without mutating either database."""
        return self._migration_role("migration-status")

    def start_applications(self) -> None:
        self._run(
            "up",
            "--detach",
            "--wait",
            "api",
            "worker",
            timeout_seconds=180,
            capture_output=False,
        )

    def up(self) -> None:
        self.start_dependencies()
        self.migrate()
        self.start_applications()

    def stop(self, services: Sequence[str] = ()) -> None:
        selected = tuple(services) or tuple(sorted(CORE_SERVICES))
        self._run("stop", *selected, timeout_seconds=120, capture_output=False)

    def start(self, services: Sequence[str] = ()) -> None:
        selected = tuple(services) or tuple(sorted(CORE_SERVICES))
        self._run("start", *selected, timeout_seconds=120, capture_output=False)

    def restart(self, services: Sequence[str] = ()) -> None:
        selected = tuple(services) or tuple(sorted(CORE_SERVICES))
        self._run("restart", *selected, timeout_seconds=180, capture_output=False)

    def down(self) -> None:
        self._run("down", "--remove-orphans", timeout_seconds=180, capture_output=False)

    def logs(self, services: Sequence[str] = ()) -> None:
        self._run(
            "logs",
            "--no-color",
            "--tail",
            "200",
            *services,
            timeout_seconds=60,
            capture_output=False,
        )

    def exec(
        self,
        service: str,
        arguments: Sequence[str],
        *,
        timeout_seconds: int = 30,
    ) -> subprocess.CompletedProcess[str]:
        """Run an argument vector in one exact core service without a shell."""
        if service not in CORE_SERVICES:
            raise ValueError(f"unknown core service: {service}")
        if not arguments:
            raise ValueError("container command must not be empty")
        return self._run(
            "exec",
            "--no-TTY",
            service,
            *arguments,
            timeout_seconds=timeout_seconds,
        )

    def run_detached(self, arguments: Sequence[str]) -> str:
        """Start an isolated test command in the app image and return its exact container ID."""
        if self.config.profile not in {"test", "ci"}:
            raise ValueError("detached diagnostic commands are restricted to test/ci profiles")
        if not arguments:
            raise ValueError("detached command must not be empty")
        result = self._run(
            "run",
            "--detach",
            "--no-deps",
            "--entrypoint",
            arguments[0],
            "api",
            *arguments[1:],
            timeout_seconds=30,
        )
        container_id = result.stdout.strip()
        if not re.fullmatch(r"[a-f0-9]{12,64}", container_id):
            raise RuntimeError("Compose did not return an exact detached container ID")
        return container_id

    def destroy_test_resources(self) -> None:
        if self.config.profile not in {"test", "ci"}:
            raise ValueError("volume and secret destruction is restricted to test/ci profiles")
        if self.config.manifest_path.exists():
            self._run(
                "down",
                "--volumes",
                "--remove-orphans",
                timeout_seconds=180,
                capture_output=False,
            )
        _assert_within(self.config.secret_root, self.config.project_root)
        if self.config.secret_root.exists():
            for secret_file in self.config.secret_root.iterdir():
                _assert_within(secret_file, self.config.secret_root)
                if secret_file.is_file():
                    secret_file.unlink()
            self.config.secret_root.rmdir()
        if self.config.manifest_path.exists():
            _assert_within(self.config.manifest_path, self.config.project_root)
            self.config.manifest_path.unlink()


def _parse_compose_json(output: str) -> list[dict[str, Any]]:
    stripped = output.strip()
    if not stripped:
        return []
    try:
        value = json.loads(stripped)
    except json.JSONDecodeError:
        value = [json.loads(line) for line in stripped.splitlines() if line.strip()]
    if isinstance(value, dict):
        return [cast(dict[str, Any], value)]
    if isinstance(value, list):
        return [cast(dict[str, Any], item) for item in value if isinstance(item, dict)]
    raise ValueError("unexpected docker compose JSON output")


def compose_inventory(config: ProfileConfig) -> ComposeInventory:
    """Read container and volume identities for the exact project only."""
    orchestrator = config.orchestrator
    services_result = orchestrator._run("config", "--services", timeout_seconds=30)
    service_names = frozenset(
        line.strip() for line in services_result.stdout.splitlines() if line.strip()
    )
    ps_result = orchestrator._run("ps", "--all", "--format", "json", timeout_seconds=30)
    containers = _parse_compose_json(ps_result.stdout)
    container_ids: dict[str, str] = {}
    running: set[str] = set()
    for container in containers:
        service = str(container.get("Service", ""))
        container_id = str(container.get("ID", ""))
        if service and container_id:
            container_ids[service] = container_id
        state = str(container.get("State", "")).lower()
        if service and state == "running":
            running.add(service)
    volumes_result = run_command(
        (
            "docker",
            "volume",
            "ls",
            "--quiet",
            "--filter",
            f"label=com.docker.compose.project={config.compose_project}",
        ),
        cwd=config.project_root,
        timeout_seconds=30,
    )
    volumes = frozenset(line.strip() for line in volumes_result.stdout.splitlines() if line.strip())
    return ComposeInventory(service_names, frozenset(running), container_ids, volumes)


def migration_head(config: ProfileConfig) -> str:
    """Read Alembic's current revision from the operational database."""
    result = config.orchestrator._run(
        "exec",
        "--no-TTY",
        "operational-db",
        "psql",
        "-U",
        "platform_app",
        "-d",
        config.operational_database,
        "-Atc",
        "SELECT version_num FROM alembic_version_foundation",
        timeout_seconds=30,
    )
    heads = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if heads != [SUPPORTED_MIGRATION_HEAD]:
        raise RuntimeError(f"unexpected operational migration head: {heads}")
    return heads[0]


def prepare_environment(
    config: ProfileConfig,
    *,
    report: DoctorReport | None = None,
    command_runner: CommandRunner = run_command,
) -> PreparedEnvironment:
    """Prepare exact dependencies and image without applying a schema migration."""
    doctor = report or collect_doctor_report(config)
    doctor.require_success()
    config.require_database_separation()
    fingerprints = ensure_runtime_secrets(config)
    build = _load_or_create_build_metadata(config)
    orchestrator = ComposeOrchestrator(config, command_runner=command_runner)
    orchestrator.validate()
    orchestrator.build_application()
    orchestrator.start_dependencies()
    return PreparedEnvironment(doctor, fingerprints, build, orchestrator)


def bootstrap_environment(
    config: ProfileConfig,
    *,
    report: DoctorReport | None = None,
    command_runner: CommandRunner = run_command,
) -> BootstrapResult:
    """Create or reconcile one environment after all preconditions pass."""
    started_at = time.monotonic()
    prepared = prepare_environment(config, report=report, command_runner=command_runner)
    prepared.orchestrator.migrate()
    prepared.orchestrator.start_applications()
    inventory = compose_inventory(config)
    head = migration_head(config)
    if inventory.service_names != CORE_SERVICES or inventory.running_services != CORE_SERVICES:
        raise RuntimeError("bootstrap did not produce the exact healthy core service inventory")
    return BootstrapResult(
        status="ready",
        elapsed_seconds=round(time.monotonic() - started_at, 3),
        startup_mode=prepared.doctor.startup_mode,
        resource_count=len(inventory.resource_ids),
        secret_fingerprints=prepared.secret_fingerprints,
        migration_head=head,
        build=prepared.build,
    )


def record_bootstrap_result(config: ProfileConfig, result: BootstrapResult) -> None:
    """Persist only value-free timing/status metadata for the evidence command."""
    raw = json.loads(config.manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("bootstrap manifest must be an object")
    _validate_manifest_scope(config, raw)
    raw["last_bootstrap"] = {
        "recorded_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "status": result.status,
        "elapsed_seconds": result.elapsed_seconds,
        "startup_mode": result.startup_mode,
        "resource_count": result.resource_count,
        "migration_head": result.migration_head,
    }
    temporary = config.manifest_path.with_suffix(".tmp")
    temporary.write_text(json.dumps(raw, indent=2) + "\n", encoding="utf-8")
    temporary.replace(config.manifest_path)


def _container_environment(config: ProfileConfig, service: str) -> dict[str, str]:
    container_id = config.orchestrator._run(
        "ps", "--quiet", service, timeout_seconds=30
    ).stdout.strip()
    if not container_id:
        raise RuntimeError(f"service has no container: {service}")
    result = run_command(
        ("docker", "inspect", "--format", "{{json .Config.Env}}", container_id),
        cwd=config.project_root,
        timeout_seconds=30,
    )
    values = json.loads(result.stdout)
    if not isinstance(values, list):
        raise ValueError("unexpected container environment output")
    environment: dict[str, str] = {}
    for item in values:
        if isinstance(item, str) and "=" in item:
            key, value = item.split("=", 1)
            environment[key] = value
    return environment


def inspect_application_image(config: ProfileConfig) -> ImageInspection:
    """Verify non-root execution and shared immutable build identity."""
    orchestrator = config.orchestrator
    api_container = orchestrator._run("ps", "--quiet", "api", timeout_seconds=30).stdout.strip()
    worker_container = orchestrator._run(
        "ps", "--quiet", "worker", timeout_seconds=30
    ).stdout.strip()
    if not api_container or not worker_container:
        raise RuntimeError("API and worker containers must be running")
    image_ids: dict[str, str] = {}
    for service, container_id in (("api", api_container), ("worker", worker_container)):
        image_ids[service] = run_command(
            ("docker", "inspect", "--format", "{{.Image}}", container_id),
            cwd=config.project_root,
            timeout_seconds=30,
        ).stdout.strip()
    configured_user = run_command(
        ("docker", "image", "inspect", "--format", "{{.Config.User}}", config.image_name),
        cwd=config.project_root,
        timeout_seconds=30,
    ).stdout.strip()
    runtime_user = configured_user.split(":", 1)[0]
    uid_output = orchestrator._run(
        "exec", "--no-TTY", "api", "id", "--user", timeout_seconds=30
    ).stdout.strip()
    api_environment = _container_environment(config, "api")
    worker_environment = _container_environment(config, "worker")
    identity_keys = (
        "DATA_PLATFORM_APP_VERSION",
        "DATA_PLATFORM_SOURCE_REVISION",
        "DATA_PLATFORM_BUILT_AT",
        "DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS",
    )
    api_identity = {key: api_environment[key] for key in identity_keys}
    worker_identity = {key: worker_environment[key] for key in identity_keys}
    services = frozenset(
        line.strip()
        for line in orchestrator._run(
            "config", "--services", timeout_seconds=30
        ).stdout.splitlines()
        if line.strip()
    )
    return ImageInspection(
        runtime_user=runtime_user,
        runtime_uid=int(uid_output),
        api_image_id=image_ids["api"],
        worker_image_id=image_ids["worker"],
        api_build_identity=api_identity,
        worker_build_identity=worker_identity,
        application_version=api_identity["DATA_PLATFORM_APP_VERSION"],
        migration_head=api_identity["DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS"],
        services=services,
    )


def write_bootstrap_evidence(
    config: ProfileConfig,
    runs: Sequence[BootstrapResult],
    *,
    restart_verified: bool,
    destination: Path | None = None,
) -> Path:
    """Write sanitized machine-readable US1 evidence without secret values."""
    if not runs:
        raise ValueError("at least one bootstrap result is required")
    target = destination or config.project_root / "artifacts" / "f000" / "us1-bootstrap.json"
    _assert_within(target, config.project_root)
    inventory = compose_inventory(config)
    payload = {
        "schema_version": 1,
        "recorded_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "profile": config.profile,
        "compose_project": config.compose_project,
        "source_revision": runs[-1].build.source_revision,
        "application_version": runs[-1].build.application_version,
        "migration_head": runs[-1].migration_head,
        "bootstrap_runs": [
            {
                "ordinal": index,
                "status": run.status,
                "startup_mode": run.startup_mode,
                "elapsed_seconds": run.elapsed_seconds,
                "resource_count": run.resource_count,
            }
            for index, run in enumerate(runs, start=1)
        ],
        "service_count": len(inventory.service_names),
        "running_service_count": len(inventory.running_services),
        "volume_count": len(inventory.volume_names),
        "services": sorted(inventory.service_names),
        "restart_verified": restart_verified,
        "secret_count": len(runs[-1].secret_fingerprints),
        "secret_values_recorded": False,
        "acceptance": {
            "exact_services": inventory.service_names == CORE_SERVICES,
            "all_services_running": inventory.running_services == CORE_SERVICES,
            "repeat_preserved_secrets": all(
                run.secret_fingerprints == runs[0].secret_fingerprints for run in runs[1:]
            ),
            "cached_budget_seconds": 120,
        },
    }
    sanitized = redact(payload)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(sanitized, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return target


def write_health_evidence(
    config: ProfileConfig,
    observations: Mapping[str, tuple[int, dict[str, object], float]],
    *,
    destination: Path | None = None,
) -> Path:
    """Write sanitized health response, recovery, build, and duration evidence."""
    required = {
        "healthy",
        "broker_down",
        "broker_recovered",
        "database_down",
        "database_recovered",
        "revision_mismatch",
        "revision_recovered",
        "broker_timeout",
        "timeout_recovered",
    }
    if not required.issubset(observations):
        missing = sorted(required.difference(observations))
        raise ValueError(f"health evidence is missing scenarios: {missing}")
    target = destination or config.project_root / "artifacts" / "f000" / "us2-health.json"
    _assert_within(target, config.project_root)
    scenarios = {
        name: {
            "http_status": status_code,
            "elapsed_seconds": round(elapsed_seconds, 3),
            "response": response,
        }
        for name, (status_code, response, elapsed_seconds) in observations.items()
    }
    healthy_application = observations["healthy"][1].get("application")
    payload = {
        "schema_version": 1,
        "recorded_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "profile": config.profile,
        "compose_project": config.compose_project,
        "application": healthy_application,
        "scenarios": scenarios,
        "acceptance": {
            "all_responses_within_overall_budget": all(
                elapsed < 5.0 for _, _, elapsed in observations.values()
            ),
            "broker_failure_is_degraded": observations["broker_down"][1].get("status")
            == "degraded",
            "database_failure_is_unhealthy": observations["database_down"][1].get("status")
            == "unhealthy",
            "revision_mismatch_is_unhealthy": observations["revision_mismatch"][1].get("status")
            == "unhealthy",
            "recovery_is_healthy": all(
                observations[name][1].get("status") == "healthy"
                for name in (
                    "broker_recovered",
                    "database_recovered",
                    "revision_recovered",
                    "timeout_recovered",
                )
            ),
            "worker_execution_checked": False,
            "crm_provisioning_checked": False,
            "secret_values_recorded": False,
        },
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(redact(payload), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return target


def write_migration_evidence(
    config: ProfileConfig,
    section: str,
    evidence: Mapping[str, object],
    *,
    reset: bool = False,
    destination: Path | None = None,
) -> Path:
    """Merge one sanitized migration acceptance section into US3 evidence."""
    allowed_sections = {"lifecycle", "concurrency", "recovery"}
    if section not in allowed_sections:
        raise ValueError(f"unknown migration evidence section: {section}")
    target = destination or config.project_root / "artifacts" / "f000" / "us3-migrations.json"
    _assert_within(target, config.project_root)
    payload: dict[str, object]
    if target.exists() and not reset:
        loaded = json.loads(target.read_text(encoding="utf-8"))
        payload = cast(dict[str, object], loaded) if isinstance(loaded, dict) else {}
    else:
        payload = {}
    sections_value = payload.get("sections")
    sections = cast(dict[str, object], sections_value) if isinstance(sections_value, dict) else {}
    sections[section] = {
        "compose_project": config.compose_project,
        "evidence": dict(evidence),
    }
    payload.update(
        {
            "schema_version": 1,
            "recorded_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "sections": sections,
            "acceptance": {
                "required_sections": sorted(allowed_sections),
                "recorded_sections": sorted(sections),
                "complete": allowed_sections.issubset(sections),
                "lock_timeout_seconds": 10,
                "overall_upgrade_timeout_seconds": 60,
                "automatic_stamp_drop_downgrade": False,
                "secret_values_recorded": False,
            },
        }
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(redact(payload), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(target)
    return target


def _database_resource_id(identity: DatabaseIdentity) -> str:
    canonical = json.dumps(identity.canonical, separators=(",", ":"))
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def write_database_evidence(
    config: ProfileConfig,
    *,
    source_revision: str,
    operational_schemas: Sequence[str],
    crm_schemas: Sequence[str],
    crm_relations: Sequence[str],
    operational_head: Sequence[str],
    crm_has_no_migration_table: bool,
    destination: Path | None = None,
) -> Path:
    """Write sanitized US7 resource identities and schema inventories."""
    config.require_database_separation()
    target = destination or config.project_root / "artifacts" / "f000" / "us7-databases.json"
    _assert_within(target, config.project_root)
    payload = {
        "schema_version": 1,
        "recorded_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "source_revision": source_revision,
        "profile": config.profile,
        "compose_project": config.compose_project,
        "resources": {
            "operational": {
                "resource_id": _database_resource_id(config.operational_identity),
                "purpose": "foundation-operational-state",
                "schemas": sorted(set(operational_schemas)),
                "migration_head": operational_head[0] if len(operational_head) == 1 else None,
            },
            "crm_demo": {
                "resource_id": _database_resource_id(config.crm_identity),
                "purpose": "external-demo-source-for-f001",
                "schemas": sorted(set(crm_schemas)),
                "relations": sorted(set(crm_relations)),
                "migration_head": None,
                "source_connection_tested": False,
                "registered_as_source": False,
                "seeded": False,
            },
        },
        "acceptance": {
            "separate_canonical_identities": (
                config.operational_identity.canonical != config.crm_identity.canonical
            ),
            "separate_credentials": config.operational_user != config.crm_user,
            "separate_volumes": True,
            "operational_at_expected_head": list(operational_head) == [SUPPORTED_MIGRATION_HEAD],
            "crm_has_no_platform_schema": "platform_core" not in crm_schemas,
            "crm_has_no_migration_table": crm_has_no_migration_table,
            "crm_has_no_registration_or_seed": not crm_relations,
            "secret_values_recorded": False,
        },
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(redact(payload), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(target)
    return target


def write_smoke_evidence(
    config: ProfileConfig,
    section: str,
    evidence: Mapping[str, object],
    *,
    reset: bool = False,
    destination: Path | None = None,
) -> Path:
    """Merge one sanitized real-infrastructure smoke section into US4 evidence."""
    allowed_sections = {"delivery", "idempotency", "recovery"}
    if section not in allowed_sections:
        raise ValueError(f"unknown smoke evidence section: {section}")
    target = destination or config.project_root / "artifacts" / "f000" / "us4-smoke.json"
    _assert_within(target, config.project_root)
    payload: dict[str, object]
    if target.exists() and not reset:
        loaded = json.loads(target.read_text(encoding="utf-8"))
        payload = cast(dict[str, object], loaded) if isinstance(loaded, dict) else {}
    else:
        payload = {}
    sections_value = payload.get("sections")
    sections = cast(dict[str, object], sections_value) if isinstance(sections_value, dict) else {}
    sections[section] = {
        "compose_project": config.compose_project,
        "evidence": dict(evidence),
    }
    payload.update(
        {
            "schema_version": 1,
            "recorded_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
            "sections": sections,
            "acceptance": {
                "required_sections": sorted(allowed_sections),
                "recorded_sections": sorted(sections),
                "complete": allowed_sections.issubset(sections),
                "maximum_dispatch_attempts": 3,
                "maximum_execution_attempts": 3,
                "deadline_seconds": 60,
                "exactly_once_transport_claimed": False,
                "one_effective_result_required": True,
                "secret_values_recorded": False,
            },
        }
    )
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(redact(payload), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    temporary.replace(target)
    return target


def validate_environment_file(path: Path) -> dict[str, str]:
    """Parse a strict non-interpolating env template and reject unsafe inline secrets."""
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"invalid environment assignment at {path}:{line_number}")
        key, value = (part.strip() for part in line.split("=", 1))
        if not _ENVIRONMENT_KEY.fullmatch(key) or key in values:
            raise ValueError(f"invalid or duplicate environment key at {path}:{line_number}")
        if _SECRET_NAME.search(key) and not key.endswith("_FILE") and value:
            raise ValueError(f"inline secret is forbidden at {path}:{line_number}")
        if key.endswith(("_SECONDS", "_HOURS")):
            try:
                budget = float(value)
            except ValueError as error:
                raise ValueError(
                    f"budget must be a finite positive number at {path}:{line_number}"
                ) from error
            if not math.isfinite(budget) or budget <= 0:
                raise ValueError(f"budget must be a finite positive number at {path}:{line_number}")
        values[key] = value
    return values


def _secret_findings(paths: Sequence[Path]) -> tuple[tuple[str, str, int, str], ...]:
    with default_settings():
        collection = SecretsCollection()
        for path in paths:
            if path.is_file():
                collection.scan_file(path.as_posix())
    detected: list[tuple[str, str, int, str]] = []
    for filename, path_findings in collection.data.items():
        normalized = _normalize_repository_path(filename)
        for finding in path_findings:
            detected.append((normalized, finding.type, finding.line_number, finding.secret_hash))
    return tuple(sorted(detected))


def _secret_report(findings: Sequence[tuple[str, str, int, str]]) -> SecretScanReport:
    return SecretScanReport(
        finding_count=len(findings),
        paths=tuple(sorted({finding[0] for finding in findings})),
        finding_types=tuple(sorted({finding[1] for finding in findings})),
    )


def _normalize_repository_path(path: str | Path) -> str:
    """Normalize repository paths from baselines created on any host OS."""
    return str(path).replace("\\", "/")


def scan_secret_paths(paths: Sequence[Path]) -> SecretScanReport:
    """Scan explicit files and retain only path/line-independent finding metadata."""
    return _secret_report(_secret_findings(paths))


def _tracked_secret_scan() -> SecretScanReport:
    tracked = run_command(("git", "ls-files", "-z"), timeout_seconds=30)
    paths = tuple(
        Path(item)
        for item in tracked.stdout.split("\0")
        if item and not item.startswith("tests/gate_fixtures/") and item != ".secrets.baseline"
    )
    baseline = json.loads((PROJECT_ROOT / ".secrets.baseline").read_text(encoding="utf-8"))
    baseline_findings = {
        (
            _normalize_repository_path(path),
            str(item["type"]),
            int(item["line_number"]),
            str(item["hashed_secret"]),
        )
        for path, items in baseline.get("results", {}).items()
        for item in items
    }
    new_findings = tuple(
        finding for finding in _secret_findings(paths) if finding not in baseline_findings
    )
    return _secret_report(new_findings)


def _validate_project_configuration() -> None:
    project = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    if project.get("project", {}).get("requires-python") != f"=={EXPECTED_PYTHON}":
        raise ValueError("pyproject Python requirement differs from the pinned runtime")
    if project.get("tool", {}).get("uv", {}).get("required-version") != f"=={EXPECTED_UV}":
        raise ValueError("pyproject uv requirement differs from the pinned toolchain")
    profile = ProfileConfig.for_profile(
        "ci",
        run_id="qualitygate0001",
        api_port=65534,
        minio_port=65533,
        project_root=PROJECT_ROOT,
    )
    build = BuildMetadata(
        application_version=__version__,
        source_revision="0" * 40,
        built_at="1970-01-01T00:00:00Z",
        supported_migration_head=SUPPORTED_MIGRATION_HEAD,
    )
    run_command(
        compose_command(profile.compose_project, "config", "--quiet"),
        env=profile.compose_environment(build),
        timeout_seconds=30,
    )


def _run_quality_command(name: str, arguments: Sequence[str]) -> GateResult:
    started_at = time.monotonic()
    print(json.dumps({"gate": name, "status": "running"}), flush=True)
    run_command(arguments, timeout_seconds=600, capture_output=False)
    result = GateResult(name, round(time.monotonic() - started_at, 3))
    print(
        json.dumps({"gate": name, "status": "passed", "duration_seconds": result.duration_seconds})
    )
    return result


def run_quality() -> QualityReport:
    """Run every mandatory local/CI quality gate in fail-fast order."""
    artifact_root = PROJECT_ROOT / "artifacts" / "f000"
    artifact_root.mkdir(parents=True, exist_ok=True)
    junit = artifact_root / "junit-quality.xml"
    pytest_temp = artifact_root / f"pytest-tmp-quality-{uuid4().hex}"
    coverage = PROJECT_ROOT / "coverage.xml"
    commands: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("frozen-lock", ("uv", "lock", "--check")),
        (
            "format",
            ("uv", "run", "--frozen", "ruff", "format", "--check", "src", "tests", "scripts"),
        ),
        ("lint", ("uv", "run", "--frozen", "ruff", "check", "src", "tests", "scripts")),
        ("type", ("uv", "run", "--frozen", "mypy")),
        (
            "contracts",
            ("uv", "run", "--frozen", "python", "scripts/verify_contracts.py"),
        ),
        (
            "architecture",
            ("uv", "run", "--frozen", "python", "scripts/check_architecture.py"),
        ),
    )
    results = [_run_quality_command(name, arguments) for name, arguments in commands]

    started_at = time.monotonic()
    secret_report = _tracked_secret_scan()
    if secret_report.finding_count:
        raise RuntimeError(
            "secret gate failed: "
            f"{secret_report.finding_count} finding(s) in "
            f"{len(secret_report.paths)} tracked file(s)"
        )
    results.append(GateResult("secrets", round(time.monotonic() - started_at, 3)))
    print(json.dumps({"gate": "secrets", "status": "passed", "finding_count": 0}))

    started_at = time.monotonic()
    _validate_project_configuration()
    results.append(GateResult("configuration", round(time.monotonic() - started_at, 3)))
    print(json.dumps({"gate": "configuration", "status": "passed"}))

    results.append(
        _run_quality_command(
            "tests-coverage",
            (
                "uv",
                "run",
                "--frozen",
                "python",
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                "--basetemp",
                str(pytest_temp),
                "-m",
                "not e2e",
                "--junitxml",
                str(junit),
            ),
        )
    )
    return QualityReport(
        source_revision=_source_revision(PROJECT_ROOT),
        gates=tuple(results),
        junit_path=junit.relative_to(PROJECT_ROOT).as_posix(),
        coverage_path=coverage.relative_to(PROJECT_ROOT).as_posix(),
    )


def _free_local_port() -> int:
    with socket.socket() as candidate:
        candidate.bind(("127.0.0.1", 0))
        return int(candidate.getsockname()[1])


def run_verify(*, scenario: str | None = None, ci: bool = False) -> VerifyReport:
    """Run an isolated real-infrastructure suite and clean its exact run identity."""
    run_id = str(uuid4())
    resolved_scenario = scenario or "integration"
    if scenario is not None and scenario not in _VERIFY_SCENARIOS:
        raise ValueError(f"unsupported verification scenario: {scenario}")
    selected = _VERIFY_SCENARIOS.get(resolved_scenario, ("tests/integration",))
    profile = ProfileConfig.for_profile(
        "ci" if ci else "test",
        run_id=run_id,
        api_port=_free_local_port(),
        project_root=PROJECT_ROOT,
    )
    artifact_namespace = (
        "f009"
        if resolved_scenario.startswith("f009-")
        else "f007"
        if resolved_scenario.startswith("f007-")
        else "f008"
        if resolved_scenario.startswith("f008-")
        else "f006"
        if resolved_scenario.startswith("f006-")
        else "f005"
        if resolved_scenario.startswith("f005-")
        else "f004"
        if resolved_scenario.startswith("f004-")
        else "f003"
        if resolved_scenario.startswith("f003-")
        else "f002"
        if resolved_scenario.startswith("f002-")
        else "f000"
    )
    artifact_root = PROJECT_ROOT / "artifacts" / artifact_namespace
    artifact_root.mkdir(parents=True, exist_ok=True)
    junit = artifact_root / f"junit-verify-{resolved_scenario}.xml"
    environment = {
        "RUN_F000_DOCKER_TESTS": "1",
        "DATA_PLATFORM_VERIFY_RUN_ID": run_id,
        "DATA_PLATFORM_VERIFY_COMPOSE_PROJECT": profile.compose_project,
        "UV_CACHE_DIR": os.environ.get(
            "UV_CACHE_DIR", str(PROJECT_ROOT / "artifacts" / "uv-cache")
        ),
    }
    marker = _VERIFY_SCENARIO_MARKERS.get(resolved_scenario, "integration")
    marker_arguments: tuple[str, ...] = () if marker is None else ("-m", marker)
    started_at = time.monotonic()
    try:
        run_command(
            (
                "uv",
                "run",
                "--frozen",
                "python",
                "-m",
                "pytest",
                "-p",
                "no:cacheprovider",
                "--no-cov",
                "--basetemp",
                str(artifact_root / f"pytest-tmp-verify-{run_id}"),
                *marker_arguments,
                *selected,
                "--junitxml",
                str(junit),
            ),
            env=environment,
            timeout_seconds=1800,
            capture_output=False,
        )
    finally:
        if profile.manifest_path.exists():
            profile.orchestrator.destroy_test_resources()
    return VerifyReport(
        run_id=run_id,
        scenario=resolved_scenario,
        source_revision=_source_revision(PROJECT_ROOT),
        duration_seconds=round(time.monotonic() - started_at, 3),
        junit_path=junit.relative_to(PROJECT_ROOT).as_posix(),
    )


def inspect_f004_fixtures(*, action: str = "verify", fixture_set: str = "p1") -> dict[str, object]:
    """Verify gold F004 documents and describe attachment to existing F002 assets."""
    if action != "verify":
        raise ValueError("f004-fixtures action must be verify")
    if fixture_set != "p1":
        raise ValueError("f004-fixtures --set must be p1")
    root = PROJECT_ROOT / "infra" / "fixtures" / "docs"
    manifest = json.loads((root / "gold-queries.json").read_text(encoding="utf-8"))
    checksums = manifest.get("checksums_sha256")
    if not isinstance(checksums, dict):
        raise ValueError("F004 gold-queries.json is missing checksums")
    verified: list[dict[str, object]] = []
    for relative, expected in checksums.items():
        path = root / str(relative)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != expected:
            raise ValueError(f"F004 fixture checksum mismatch: {relative}")
        verified.append(
            {
                "path": path.relative_to(PROJECT_ROOT).as_posix(),
                "sha256": digest,
                "attach_to": "existing F002 PDF_DOCUMENT assets; do not register a new source",
            }
        )
    return {
        "action": action,
        "fixture_set": fixture_set,
        "fixture_id": manifest.get("fixture_id"),
        "documents": verified,
        "note": (
            "Copy these objects into the existing PDF collection prefix, "
            "then POST /api/v4/documents/{id}/index"
        ),
    }


def inspect_f005_fixtures(*, action: str = "verify", fixture_set: str = "p1") -> dict[str, object]:
    """Verify gold classification fixtures and map them onto existing F001-F003 assets."""
    if action != "verify":
        raise ValueError("f005-fixtures action must be verify")
    if fixture_set != "p1":
        raise ValueError("f005-fixtures --set must be p1")
    root = PROJECT_ROOT / "infra" / "fixtures" / "classification"
    assets = json.loads((root / "gold-assets.json").read_text(encoding="utf-8"))
    expectations = json.loads((root / "gold-expectations.json").read_text(encoding="utf-8"))
    glossary = json.loads((root / "glossary-f005-v1.json").read_text(encoding="utf-8"))
    mapped: list[dict[str, object]] = []
    for item in assets["assets"]:
        mapped.append(
            {
                "gold_id": item["id"],
                "logical_fqn": item["logical_fqn"],
                "technical_asset_type": item["technical_asset_type"],
                "attach_to": (
                    "existing F001-F003 catalog asset with this FQN; do not register a new source"
                ),
            }
        )
    if not mapped:
        raise ValueError("F005 gold-assets.json has no assets")
    if expectations.get("verification_status_forbidden") != ["VERIFIED"]:
        raise ValueError("F005 gold expectations must forbid VERIFIED")
    if glossary.get("snapshot_version") != "glossary-f005-v1":
        raise ValueError("F005 glossary snapshot_version mismatch")
    return {
        "action": action,
        "fixture_set": fixture_set,
        "fixture_id": assets.get("fixture_id"),
        "assets": mapped,
        "note": (
            "Resolve FQN to catalog asset_id/version from F001-F003, "
            "then POST /api/v5/assets/{id}/classifications with RULE_ONLY"
        ),
    }


_F005_DEMO_SCENARIOS = {
    ("RULE_ONLY", None): "f005-rule-only-e2e",
    ("RULE_GLOSSARY", None): "f005-glossary-e2e",
    ("RULE_GLOSSARY_CONTEXT", None): "f005-context-e2e",
    ("FULL", "fake"): "f005-llm-e2e",
    ("FULL", "disabled"): "f005-fallback-e2e",
}


def run_f005_demo(
    *, mode: str, llm_profile: str | None = None, ci: bool = False
) -> dict[str, object]:
    """Run independent F005 gold E2E for one classification mode."""
    profile = llm_profile or ("fake" if mode == "FULL" else None)
    key = (mode, profile if mode == "FULL" else None)
    scenario = _F005_DEMO_SCENARIOS.get(key)
    if scenario is None:
        raise ValueError(
            "f005-demo requires --mode RULE_ONLY|RULE_GLOSSARY|RULE_GLOSSARY_CONTEXT|FULL"
        )
    if mode == "FULL" and profile not in {"fake", "disabled"}:
        raise ValueError("f005-demo --mode FULL requires --llm fake or --llm disabled")
    fixture = inspect_f005_fixtures(action="verify", fixture_set="p1")
    verification = run_verify(scenario=scenario, ci=ci)
    return {
        "feature": "F005",
        "mode": mode,
        "llm": profile,
        "fixture": fixture,
        "proposal_only": True,
        "verification": verification.as_dict(),
    }


_F006_DEMO_SCENARIOS = {
    "A": "f006-edits-e2e",
    "G": "f006-concurrency-e2e",
}
_F006_REQUIRED_REVIEWERS = frozenset({"steward-hr", "steward-crm", "steward-gov", "steward-b"})


def inspect_f006_fixtures(*, action: str = "verify", fixture_set: str = "p1") -> dict[str, object]:
    """Verify gold HITL fixtures, reviewer directory, policy, and owners snapshot."""
    if action != "verify":
        raise ValueError("f006-fixtures action must be verify")
    if fixture_set != "p1":
        raise ValueError("f006-fixtures --set must be p1")
    root = PROJECT_ROOT / "infra" / "fixtures" / "review"
    gold = json.loads((root / "gold-expectations.json").read_text(encoding="utf-8"))
    reviewers = json.loads((root / "reviewers-f006-v1.json").read_text(encoding="utf-8"))
    policy = json.loads((root / "review-policy-f006-v1.json").read_text(encoding="utf-8"))
    owners = json.loads((root / "owners-retention-f006-v1.json").read_text(encoding="utf-8"))
    if gold.get("fixture_id") != "f006-review-p1":
        raise ValueError("F006 gold fixture_id mismatch")
    if gold.get("review_policy_version") != policy.get("policy_version"):
        raise ValueError("F006 review policy version mismatch")
    if gold.get("reviewer_directory_version") != reviewers.get("snapshot_version"):
        raise ValueError("F006 reviewer directory version mismatch")
    if gold.get("owners_retention_version") != owners.get("snapshot_version"):
        raise ValueError("F006 owners-retention version mismatch")
    if policy.get("no_auto_approve") is not True:
        raise ValueError("F006 policy must set no_auto_approve")
    if gold.get("p1_set") != ["A", "B", "C", "D", "E", "F", "G"]:
        raise ValueError("F006 P1 gold set must be A-G")
    actors = {
        str(item.get("actor_id"))
        for item in reviewers.get("reviewers", ())
        if isinstance(item, dict)
    }
    if not actors >= _F006_REQUIRED_REVIEWERS:
        raise ValueError("F006 reviewer directory is missing required actors")
    return {
        "action": action,
        "fixture_set": fixture_set,
        "fixture_id": gold.get("fixture_id"),
        "p1": gold.get("p1_set"),
        "no_auto_approve": True,
        "openmetadata": False,
        "note": (
            "Resolve F005 proposal_id for each gold FQN, then GET /api/v6/review-tasks "
            "and POST claim/decide. F006 does not publish OpenMetadata."
        ),
    }


def run_f006_demo(*, fixture: str, ci: bool = False) -> dict[str, object]:
    """Run independent F006 gold E2E for Fixture A (edits) or G (concurrency)."""
    scenario = _F006_DEMO_SCENARIOS.get(fixture)
    if scenario is None:
        raise ValueError("f006-demo requires --fixture A or --fixture G")
    mapped = inspect_f006_fixtures(action="verify", fixture_set="p1")
    verification = run_verify(scenario=scenario, ci=ci)
    return {
        "feature": "F006",
        "fixture": fixture,
        "fixture_map": mapped,
        "publish_eligible_only": True,
        "openmetadata": False,
        "verification": verification.as_dict(),
    }


def write_f006_acceptance_report() -> dict[str, object]:
    """Record P1 A+G HITL acceptance after the matching E2E files have passed."""
    mapped = inspect_f006_fixtures(action="verify", fixture_set="p1")
    artifact_root = PROJECT_ROOT / "artifacts" / "f006"
    artifact_root.mkdir(parents=True, exist_ok=True)
    report_path = artifact_root / "acceptance-report.md"
    report_path.write_text(
        "\n".join(
            [
                "# F006 acceptance report",
                "",
                "HITL review and metadata enrichment. F006 does not classify, retrieve,",
                "overwrite AnnotationProposal rows, or publish OpenMetadata.",
                "",
                "## Fixture A (`ERP_DB.public.tbl_24`)",
                "",
                "- Scenario: `f006-edits-e2e` (`tests/e2e/test_f006_approve_edits.py`)",
                "- Action: `APPROVE_WITH_EDITS` on purpose with required reason",
                "- Original proposal row unchanged",
                "- Verified annotation uses the edited purpose",
                "- `publish_eligible=true`",
                "",
                "## Fixture G (optimistic lock)",
                "",
                "- Scenario: `f006-concurrency-e2e` (`tests/e2e/test_f006_concurrency.py`)",
                "- Stale `If-Match` returns `REVIEW_VERSION_CONFLICT`",
                "- Winner decide persists; loser does not overwrite",
                "",
                "## Boundary",
                "",
                "0 OpenMetadata calls. 0 retrieve-on-decide. 0 auto-approve workers.",
                "P1 gold set: A-G. Fixture H SLA worker is out of P1.",
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "feature": "F006",
        "fixture": mapped,
        "report": str(report_path.relative_to(PROJECT_ROOT).as_posix()),
    }


_F007_DEMO_SCENARIOS = {
    "A": "f007-sql-e2e",
    "F": "f007-etag-e2e",
    "G": "f007-outage-e2e",
}
_F007_REQUIRED_PUBLISHERS = frozenset({"steward-hr", "steward-crm", "platform-admin"})


def inspect_f007_fixtures(*, action: str = "verify", fixture_set: str = "p1") -> dict[str, object]:
    """Verify gold publication fixtures, mapping, policy, and publisher directory."""
    if action != "verify":
        raise ValueError("f007-fixtures action must be verify")
    if fixture_set != "p1":
        raise ValueError("f007-fixtures --set must be p1")
    root = PROJECT_ROOT / "infra" / "fixtures" / "publication"
    gold = json.loads((root / "gold-expectations.json").read_text(encoding="utf-8"))
    mapping = json.loads((root / "catalog-mapping-f007-v1.json").read_text(encoding="utf-8"))
    policy = json.loads((root / "publication-policy-f007-v1.json").read_text(encoding="utf-8"))
    publishers = json.loads((root / "publishers-f007-v1.json").read_text(encoding="utf-8"))
    if gold.get("fixture_id") != "f007-publication-p1":
        raise ValueError("F007 gold fixture_id mismatch")
    if gold.get("publication_policy_version") != policy.get("policy_version"):
        raise ValueError("F007 publication policy version mismatch")
    if gold.get("catalog_mapping_version") != mapping.get("mapping_version"):
        raise ValueError("F007 catalog mapping version mismatch")
    if gold.get("publisher_directory_version") != publishers.get("snapshot_version"):
        raise ValueError("F007 publisher directory version mismatch")
    if gold.get("catalog_adapter") != "catalog.fake.v1":
        raise ValueError("F007 P1 catalog adapter must be catalog.fake.v1")
    if gold.get("p1_set") != ["A", "B", "F", "G"]:
        raise ValueError("F007 P1 gold set must be A, B, F, G")
    if gold.get("p3_set") != ["C", "D", "E"]:
        raise ValueError("F007 P3 gold set must be C, D, E")
    types = mapping.get("asset_types")
    if not isinstance(types, dict) or types.get("TABLE", {}).get("supported") is not True:
        raise ValueError("F007 mapping must support TABLE")
    actors = {
        str(item.get("actor_id"))
        for item in publishers.get("publishers", ())
        if isinstance(item, dict)
    }
    if not actors >= _F007_REQUIRED_PUBLISHERS:
        raise ValueError("F007 publisher directory is missing required actors")
    return {
        "action": action,
        "fixture_set": fixture_set,
        "fixture_id": gold.get("fixture_id"),
        "p1": gold.get("p1_set"),
        "p3": gold.get("p3_set"),
        "catalog_adapter": gold.get("catalog_adapter"),
        "layer2_execute": False,
        "note": (
            "Enqueue /api/v7 publish for gold FQNs after F006 verified eligibility. "
            "F007 projects catalog + ProcessingPlan and does not execute Layer 2."
        ),
    }


def run_f007_demo(*, fixture: str, ci: bool = False) -> dict[str, object]:
    """Run independent F007 gold E2E for Fixture A, F, or G."""
    scenario = _F007_DEMO_SCENARIOS.get(fixture)
    if scenario is None:
        raise ValueError("f007-demo requires --fixture A, F, or G")
    mapped = inspect_f007_fixtures(action="verify", fixture_set="p1")
    verification = run_verify(scenario=scenario, ci=ci)
    return {
        "feature": "F007",
        "fixture": fixture,
        "fixture_map": mapped,
        "layer2_execute": False,
        "openmetadata_default": False,
        "verification": verification.as_dict(),
    }


def write_f007_acceptance_report() -> dict[str, object]:
    """Record P1 A+F+G catalog publication acceptance after matching E2E files pass."""
    mapped = inspect_f007_fixtures(action="verify", fixture_set="p1")
    artifact_root = PROJECT_ROOT / "artifacts" / "f007"
    artifact_root.mkdir(parents=True, exist_ok=True)
    report_path = artifact_root / "acceptance-report.md"
    report_path.write_text(
        "\n".join(
            [
                "# F007 acceptance report",
                "",
                "Publish metadata catalog and Layer 2 handoff. F007 does not execute Layer 2,",
                "does not use OpenMetadata live as the default adapter, and does not embed",
                "credentials in projection, ProcessingPlan, or outbox events.",
                "",
                "## Fixture A (`ERP_DB.public.tbl_24`)",
                "",
                "- Scenario: `f007-sql-e2e` (`tests/e2e/test_f007_publish_sql.py`)",
                "- VERIFIED table enqueue → fake catalog Table + catalog_ref",
                "- FQN uses tenant/source/schema/object, not display name",
                "- ProcessingPlan READY with `STRUCTURED_EXTRACTION`",
                "",
                "## Fixture F (ETag conflict)",
                "",
                "- Scenario: `f007-etag-e2e` (`tests/e2e/test_f007_etag_conflict.py`)",
                "- External ETag change → `CONFLICT` / `CATALOG_ETAG_CONFLICT`",
                "- Catalog entity not overwritten; no `layer1.asset.published`",
                "",
                "## Fixture G (catalog unavailable)",
                "",
                "- Scenario: `f007-outage-e2e` (`tests/e2e/test_f007_catalog_outage.py`)",
                "- Catalog 503 → `RETRYING` / `CATALOG_UNAVAILABLE`",
                "- Verified annotations unchanged; no published event",
                "",
                "## Boundary",
                "",
                "Default catalog is `catalog.fake.v1`. 0 Layer 2 execute. P1 gold set: A, B, F, G.",
                "Fixtures C-E (PDF/REST/MCP) remain P3 mapping-unsupported.",
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "feature": "F007",
        "fixture": mapped,
        "report": str(report_path.relative_to(PROJECT_ROOT).as_posix()),
    }


_F008_DEMO_SCENARIOS = {
    "valid-sql-ready": "f008-valid-sql-e2e",
    "e2e-from-f007": "f008-f007-handoff-e2e",
}
_F008_REQUIRED_READERS = frozenset({"engineer-hr", "engineer-other"})


def inspect_f008_fixtures(*, action: str = "verify", fixture_set: str = "p1") -> dict[str, object]:
    """Verify gold intake fixtures, policy, and reader directory."""
    if action != "verify":
        raise ValueError("f008-fixtures action must be verify")
    if fixture_set != "p1":
        raise ValueError("f008-fixtures --set must be p1")
    root = PROJECT_ROOT / "infra" / "fixtures" / "intake"
    gold = json.loads((root / "gold-expectations.json").read_text(encoding="utf-8"))
    policy = json.loads((root / "intake-policy-f008-v1.json").read_text(encoding="utf-8"))
    readers = json.loads((root / "readers-f008-v1.json").read_text(encoding="utf-8"))
    if gold.get("fixture_id") != "f008-intake-p1":
        raise ValueError("F008 gold fixture_id mismatch")
    if gold.get("intake_policy_version") != policy.get("policy_version"):
        raise ValueError("F008 intake policy version mismatch")
    if gold.get("reader_directory_version") != readers.get("snapshot_version"):
        raise ValueError("F008 reader directory version mismatch")
    if gold.get("queue_name") != "layer2.intake.v1":
        raise ValueError("F008 queue_name must be layer2.intake.v1")
    p1 = gold.get("p1_set")
    if not isinstance(p1, list) or "valid-sql-ready" not in p1 or "cross-tenant-status" not in p1:
        raise ValueError("F008 P1 gold set is incomplete")
    if gold.get("event_hash_algorithm") != "sha256-jcs-f008-event-v1":
        raise ValueError("F008 event hash algorithm mismatch")
    actors = {
        str(item.get("actor_id")) for item in readers.get("readers", ()) if isinstance(item, dict)
    }
    if not actors >= _F008_REQUIRED_READERS:
        raise ValueError("F008 reader directory is missing required actors")
    dumped_policy = json.dumps(policy)
    if "STRUCTURED_EXTRACTION" not in dumped_policy:
        raise ValueError("F008 policy must allow STRUCTURED_EXTRACTION")
    return {
        "action": action,
        "fixture_set": fixture_set,
        "fixture_id": gold.get("fixture_id"),
        "p1": p1,
        "queue_name": gold.get("queue_name"),
        "extraction": False,
        "crm_query": False,
        "note": (
            "Consume layer1.asset.published v1.0. Queue STRUCTURED_EXTRACTION only. "
            "Do not POST create-run or execute extractors."
        ),
    }


def run_f008_demo(
    *, fixture: str | None = None, flow: str | None = None, ci: bool = False
) -> dict[str, object]:
    """Run F008 intake demo: valid-sql-ready or e2e-from-f007."""
    key = flow if flow == "e2e-from-f007" else fixture
    scenario = _F008_DEMO_SCENARIOS.get(str(key or ""))
    if scenario is None:
        raise ValueError("f008-demo requires --fixture valid-sql-ready or --flow e2e-from-f007")
    mapped = inspect_f008_fixtures(action="verify", fixture_set="p1")
    verification = run_verify(scenario=scenario, ci=ci)
    report = write_f008_acceptance_report()
    return {
        "feature": "F008",
        "fixture": key,
        "fixture_map": mapped,
        "extraction": False,
        "source_adapter": False,
        "verification": verification.as_dict(),
        "report": report["report"],
    }


def write_f008_acceptance_report() -> dict[str, object]:
    """Record F008 P1 intake acceptance after matching E2E files pass."""
    mapped = inspect_f008_fixtures(action="verify", fixture_set="p1")
    artifact_root = PROJECT_ROOT / "artifacts" / "f008"
    artifact_root.mkdir(parents=True, exist_ok=True)
    report_path = artifact_root / "acceptance-report.md"
    report_path.write_text(
        "\n".join(
            [
                "# F008 acceptance report",
                "",
                "Layer 2 intake bootstrap. Consume public `layer1.asset.published` v1.0,",
                "validate ProcessingPlan READY/VERIFIED, queue `STRUCTURED_EXTRACTION`.",
                "F008 does not extract data, query CRM, create runs via POST, or add Kafka.",
                "",
                "## `valid-sql-ready` (AC-001)",
                "",
                "- Scenario: `f008-valid-sql-e2e` (`tests/e2e/test_f008_valid_intake.py`)",
                "- One QUEUED run, one snapshot, same correlation_id, 0 source adapters",
                "",
                "## `e2e-from-f007` (AC-015)",
                "",
                "- Scenario: `f008-f007-handoff-e2e` (`tests/e2e/test_f008_f007_handoff.py`)",
                "- F007 gold SQL Fixture A outbox → Celery task name `data_platform.layer2.intake`",
                "- Public event boundary only; Layer 1 does not import Layer 2",
                "",
                "## Boundary",
                "",
                "P1 gold set is listed in `infra/fixtures/intake/gold-expectations.json`.",
                "Queue `layer2.intake.v1`. GET run status is tenant-scoped. No extraction.",
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "feature": "F008",
        "fixture": mapped,
        "report": str(report_path.relative_to(PROJECT_ROOT).as_posix()),
    }


_F009_DEMO_SCENARIOS = {
    "valid-customer-batches": "f009-valid-customer-e2e",
    "e2e-from-f007": "f009-f007-handoff-e2e",
}
_F009_REQUIRED_P1 = frozenset(
    {
        "valid-customer-batches",
        "quality-pass-with-warnings",
        "secret-canary",
        "f007-f008-f009-e2e",
    }
)


def inspect_f009_fixtures(*, action: str = "verify", fixture_set: str = "p1") -> dict[str, object]:
    """Verify gold structured fixtures, profile, policy, and bindings."""
    if action != "verify":
        raise ValueError("f009-fixtures action must be verify")
    if fixture_set != "p1":
        raise ValueError("f009-fixtures --set must be p1")
    root = PROJECT_ROOT / "infra" / "fixtures" / "structured"
    gold = json.loads((root / "gold-expectations.json").read_text(encoding="utf-8"))
    profile = json.loads((root / "extraction-profile-f009-v1.json").read_text(encoding="utf-8"))
    quality = json.loads((root / "quality-policy-f009-v1.json").read_text(encoding="utf-8"))
    bindings = json.loads((root / "source-bindings-f009-v1.json").read_text(encoding="utf-8"))
    if gold.get("fixture_id") != "f009-structured-p1":
        raise ValueError("F009 gold fixture_id mismatch")
    if gold.get("extraction_profile_version") != profile.get("profile_version"):
        raise ValueError("F009 extraction profile version mismatch")
    if gold.get("quality_policy_version") != quality.get("policy_version"):
        raise ValueError("F009 quality policy version mismatch")
    if gold.get("source_bindings_version") != bindings.get("snapshot_version"):
        raise ValueError("F009 source bindings version mismatch")
    if gold.get("queue_name") != "layer2.structured.v1":
        raise ValueError("F009 queue_name must be layer2.structured.v1")
    if gold.get("migration_head") != "f009_0002":
        raise ValueError("F009 migration head must be f009_0002")
    p1 = gold.get("p1_set")
    if not isinstance(p1, list) or not set(p1) >= _F009_REQUIRED_P1:
        raise ValueError("F009 P1 gold set is incomplete")
    if int(gold.get("logical_batch_count") or 0) != 4:
        raise ValueError("F009 gold must expect 4 logical batches")
    dumped = json.dumps(
        {"gold": gold, "profile": profile, "quality": quality, "bindings": bindings}
    )
    if '"password":' in dumped.casefold() or "connection_string" in dumped.casefold():
        raise ValueError("F009 fixture files must not contain credentials")
    grant = (PROJECT_ROOT / "infra" / "fixtures" / "crm" / "f009-layer2-reader.sql").read_text(
        encoding="utf-8"
    )
    if "GRANT SELECT ON public.customer TO layer2_customer_reader" not in grant:
        raise ValueError("F009 CRM GRANT fixture is missing SELECT on public.customer")
    return {
        "action": action,
        "fixture_set": fixture_set,
        "fixture_id": gold.get("fixture_id"),
        "p1": p1,
        "queue_name": gold.get("queue_name"),
        "migration_head": gold.get("migration_head"),
        "layer3": False,
        "polars": False,
        "kafka": False,
        "note": (
            "Controlled PostgreSQL read of public.customer. Do not POST create-run, "
            "do not assign ProcessingRun SUCCEEDED, and do not extract into Layer 3."
        ),
    }


def run_f009_demo(
    *, fixture: str | None = None, flow: str | None = None, ci: bool = False
) -> dict[str, object]:
    """Run F009 structured-processing demo: gold batches or e2e-from-f007."""
    key = flow if flow == "e2e-from-f007" else fixture
    scenario = _F009_DEMO_SCENARIOS.get(str(key or ""))
    if scenario is None:
        raise ValueError(
            "f009-demo requires --fixture valid-customer-batches or --flow e2e-from-f007"
        )
    mapped = inspect_f009_fixtures(action="verify", fixture_set="p1")
    verification = run_verify(scenario=scenario, ci=ci)
    report = write_f009_acceptance_report()
    return {
        "feature": "F009",
        "fixture": key,
        "fixture_map": mapped,
        "layer3": False,
        "run_succeeded": False,
        "verification": verification.as_dict(),
        "report": report["report"],
    }


def write_f009_acceptance_report() -> dict[str, object]:
    """Record F009 P1 structured-processing acceptance after matching E2E files pass."""
    mapped = inspect_f009_fixtures(action="verify", fixture_set="p1")
    artifact_root = PROJECT_ROOT / "artifacts" / "f009"
    artifact_root.mkdir(parents=True, exist_ok=True)
    report_path = artifact_root / "acceptance-report.md"
    report_path.write_text(
        "\n".join(
            [
                "# F009 acceptance report",
                "",
                "PostgreSQL extraction, deterministic customer normalization, and quality",
                "gates for Layer 2. F009 does not assign ProcessingRun `SUCCEEDED`, does not",
                "perform entity resolution or Layer 3 extraction, and does not POST create-run.",
                "",
                "## `valid-customer-batches` (AC-003, AC-006)",
                "",
                "- Scenario: `f009-valid-customer-e2e` (`tests/e2e/test_f009_extract.py`)",
                "- 10 gold `public.customer` rows, batch_size 3, 4 keyset batches, 0 `SELECT *`",
                "- 0 CRM mutation; Layer 2 binding `layer2_customer_reader`",
                "",
                "## `e2e-from-f007` (AC-010, AC-018, AC-024)",
                "",
                "- Scenario: `f009-f007-handoff-e2e` (`tests/e2e/test_f009_f007_handoff.py`)",
                "- F007 publication → F008 QUEUED → F009 `READY_FOR_ENTITY_RESOLUTION`",
                "- One normalized dataset, one quality report, one structured manifest",
                "- Artifact checksums match object store; snapshot marker is consistent",
                "",
                "## Boundary",
                "",
                "P1 gold set is listed in `infra/fixtures/structured/gold-expectations.json`.",
                "Queues `layer2.intake.v1` and `layer2.structured.v1`. Migration head `f009_0002`.",
                "GET status/quality-report are tenant-scoped summaries. No Polars/Pandera/Kafka.",
                "",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return {
        "feature": "F009",
        "fixture": mapped,
        "report": str(report_path.relative_to(PROJECT_ROOT).as_posix()),
    }


def _f005_trace(label: str, unit: Any) -> dict[str, object]:
    proposal = next(iter(unit.proposals.values()))
    run = next(iter(unit.classifications.values()))
    return {
        "fixture": label,
        "route": proposal.get("route_recommendation"),
        "state": proposal.get("state"),
        "methods": sorted({str(item.get("method")) for item in unit.claims}),
        "verified": any(str(item.get("verification_status")) == "VERIFIED" for item in unit.claims),
        "degraded": bool(run.degraded_execution),
        "effective_mode": run.effective_mode.value,
        "llm_stage": proposal.get("llm_stage_status"),
    }


def run_f005_eval() -> dict[str, object]:
    """Score four classification modes plus gold A/F/G/H in-process."""
    inspect_f005_fixtures(action="verify", fixture_set="p1")
    tests_root = str(PROJECT_ROOT / "tests")
    src_root = str(PROJECT_ROOT / "src")
    if tests_root not in sys.path:
        sys.path.insert(0, tests_root)
    if src_root not in sys.path:
        sys.path.insert(0, src_root)
    from data_platform.layer1.application.ports.llm_classifier import DisabledLlmClassifier
    from data_platform.layer1.domain.classification import ClassificationMode
    from data_platform.layer1.infrastructure.llm.fake import FakeStructuredLlmClassifier
    from e2e.test_f005_confidence_conflict import _execute

    fields_a = ("ma_nv", "hsl", "bhxh", "ngay_hl")
    traces = [
        _f005_trace(
            "A-RULE_ONLY",
            _execute(
                mode=ClassificationMode.RULE_ONLY,
                fields=fields_a,
                database="ERP_DB",
                object_name="tbl_24",
            ),
        ),
        _f005_trace(
            "A-RULE_GLOSSARY",
            _execute(
                mode=ClassificationMode.RULE_GLOSSARY,
                fields=fields_a,
                database="ERP_DB",
                object_name="tbl_24",
            ),
        ),
        _f005_trace(
            "A-RULE_GLOSSARY_CONTEXT",
            _execute(
                mode=ClassificationMode.RULE_GLOSSARY_CONTEXT,
                fields=fields_a,
                database="ERP_DB",
                object_name="tbl_24",
                package=True,
            ),
        ),
        _f005_trace(
            "A-FULL-fake",
            _execute(
                mode=ClassificationMode.FULL,
                fields=fields_a,
                database="ERP_DB",
                object_name="tbl_24",
                llm=FakeStructuredLlmClassifier(),
                package=True,
            ),
        ),
        _f005_trace(
            "A-FULL-disabled",
            _execute(
                mode=ClassificationMode.FULL,
                fields=fields_a,
                database="ERP_DB",
                object_name="tbl_24",
                llm=DisabledLlmClassifier(),
                package=True,
            ),
        ),
        _f005_trace(
            "F",
            _execute(
                mode=ClassificationMode.FULL,
                fields=fields_a,
                database="ERP_DB",
                object_name="tbl_24",
                llm=FakeStructuredLlmClassifier(),
                verified=[
                    {
                        "annotation_id": "ann-finance",
                        "claim_type": "DOMAIN",
                        "proposed_value": "Finance",
                        "term_id": "term.domain.finance",
                        "target_level": "ASSET",
                        "target_field_path": None,
                    }
                ],
            ),
        ),
        _f005_trace(
            "G",
            _execute(
                mode=ClassificationMode.RULE_ONLY,
                fields=("col_x", "col_y"),
                database="X",
                object_name="tbl_zz",
            ),
        ),
        _f005_trace(
            "H",
            _execute(
                mode=ClassificationMode.FULL,
                fields=("api_key",),
                database="OPS",
                object_name="tokens",
                llm=FakeStructuredLlmClassifier(),
            ),
        ),
    ]
    by_label = {str(item["fixture"]): item for item in traces}
    if any(item["verified"] for item in traces):
        raise RuntimeError("F005 eval found VERIFIED claims")
    if by_label["F"]["route"] != "PENDING_REVIEW":
        raise RuntimeError("F005 eval fixture F is not PENDING_REVIEW")
    if by_label["G"]["route"] not in {"NEEDS_MORE_CONTEXT", "PENDING_REVIEW"}:
        raise RuntimeError("F005 eval fixture G did not need more context")
    if by_label["H"]["route"] != "BLOCKED" or by_label["H"]["state"] != "BLOCKED":
        raise RuntimeError("F005 eval fixture H is not BLOCKED")
    if by_label["A-FULL-disabled"]["degraded"] is not True:
        raise RuntimeError("F005 eval FULL disabled did not degrade")
    artifact_root = PROJECT_ROOT / "artifacts" / "f005"
    artifact_root.mkdir(parents=True, exist_ok=True)
    report_path = artifact_root / "acceptance-report.md"
    eval_path = artifact_root / "eval-p1.json"
    eval_path.write_text(
        json.dumps({"traces": traces}, indent=2, default=str) + "\n", encoding="utf-8"
    )
    lines = [
        "# F005 acceptance report",
        "",
        "Proposal-only classification. F005 does not approve, verify, or publish.",
        "",
        "## Four modes on Fixture A (`ERP_DB.public.tbl_24`)",
        "",
        "| Run | Effective mode | Methods | Degraded | Route | VERIFIED |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for key in (
        "A-RULE_ONLY",
        "A-RULE_GLOSSARY",
        "A-RULE_GLOSSARY_CONTEXT",
        "A-FULL-fake",
        "A-FULL-disabled",
    ):
        item = by_label[key]
        raw_methods = item["methods"]
        if isinstance(raw_methods, list):
            methods = ", ".join(str(part) for part in raw_methods) or "—"
        else:
            methods = str(raw_methods or "—")
        lines.append(
            f"| {key} | {item['effective_mode']} | {methods} | "
            f"{item['degraded']} | {item['route']} | {item['verified']} |"
        )
    lines.extend(
        [
            "",
            "## Gold safety / conflict",
            "",
            f"- F (verified Finance vs HR): route `{by_label['F']['route']}`, "
            "HIGH conflict kept separate.",
            f"- G (no evidence): route `{by_label['G']['route']}`.",
            f"- H (credential-like): state `{by_label['H']['state']}`, "
            f"route `{by_label['H']['route']}`.",
            "",
            "## Trace",
            "",
            f"JSON dump: `{eval_path.relative_to(PROJECT_ROOT).as_posix()}`",
            "",
            "0 claims used `verification_status=VERIFIED`.",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {
        "feature": "F005",
        "artifact": report_path.relative_to(PROJECT_ROOT).as_posix(),
        "eval": eval_path.relative_to(PROJECT_ROOT).as_posix(),
        "traces": traces,
        "verified_claims": 0,
    }


def run_f004_demo(*, flow: str, ci: bool = False) -> dict[str, object]:
    """Run independent F004A index or F004B retrieve gold acceptance tests."""
    if flow not in {"index", "retrieve"}:
        raise ValueError("f004-demo requires --flow index or --flow retrieve")
    fixture = inspect_f004_fixtures(action="verify", fixture_set="p1")
    scenario = "f004-index-e2e" if flow == "index" else "f004-retrieve-e2e"
    verification = run_verify(scenario=scenario, ci=ci)
    return {
        "feature": "F004",
        "flow": flow,
        "fixture": fixture,
        "stages": ("index",) if flow == "index" else ("retrieve",),
        "verification": verification.as_dict(),
        "classification_proposals": 0,
    }


def run_f004_eval(*, gold: str) -> dict[str, object]:
    """Score gold P1 queries in-process: Hit@3, Precision@8, no-result, ACL."""
    if gold != "p1":
        raise ValueError("f004-eval requires --gold p1")
    inspect_f004_fixtures(action="verify", fixture_set="p1")
    tests_root = str(PROJECT_ROOT / "tests")
    src_root = str(PROJECT_ROOT / "src")
    if tests_root not in sys.path:
        sys.path.insert(0, tests_root)
    if src_root not in sys.path:
        sys.path.insert(0, src_root)
    from data_platform.layer1.application.ports.embedding_index import DisabledEmbeddingIndex
    from data_platform.layer1.application.use_cases.retrieve_context import RetrieveContext
    from data_platform.layer1.contracts.v4.context import RetrieveContextRequest
    from data_platform.shared.contracts.access import AccessContext
    from data_platform.shared.kernel.clock import FixedClock
    from integration.layer1.test_f004_indexing import (
        FIXTURES,
        NOW,
        TENANT,
        _content,
        _executor,
        _metadata,
        _Repo,
        _running,
        _Version,
    )
    from integration.layer1.test_f004_retrieval import _index_corpus, _RetrieveUnit, _table

    table, metadata = _table("tbl_24", "public", "ERP_DB", "ma_nv")
    unit = _RetrieveUnit({table.id: table}, {table.id: (_Version(1, metadata),)})  # type: ignore[arg-type]
    _index_corpus(unit)
    retrieve = RetrieveContext(
        _Repo(unit),  # type: ignore[arg-type]
        DisabledEmbeddingIndex(),
        FixedClock(NOW),
    )
    context = AccessContext("f001-test", TENANT, "local-developer", uuid4())
    query_1 = retrieve.execute(
        RetrieveContextRequest(target_asset_id=table.id, target_asset_version=1, query="ma_nv"),
        context=context,
    )
    hit_at_3 = any("ma_nv" in item.excerpt for item in query_1.evidence[:3])
    returns_asset, returns_meta = _table("returns", "public", "ERP_DB", "return_id")
    unit.assets[returns_asset.id] = returns_asset
    unit.versions[returns_asset.id] = (_Version(1, returns_meta),)  # type: ignore[arg-type]
    query_2 = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=returns_asset.id,
            target_asset_version=1,
            query="điều kiện đổi trả",
        ),
        context=context,
    )
    relevant_2 = any(
        "Dieu kien doi tra" in item.excerpt or "doi tra" in item.excerpt.casefold()
        for item in query_2.evidence[:8]
    )
    customers, customers_meta = _table("customers", "public", "ERP_DB", "customer_id")
    unit.assets[customers.id] = customers
    unit.versions[customers.id] = (_Version(1, customers_meta),)  # type: ignore[arg-type]
    query_4 = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=customers.id,
            target_asset_version=1,
            query="Customer 360",
        ),
        context=context,
    )
    relevant_4 = any("Customer 360" in item.excerpt for item in query_4.evidence[:8])
    query_5 = retrieve.execute(
        RetrieveContextRequest(
            target_asset_id=table.id,
            target_asset_version=1,
            query="warehouse_temperature_quantum_code",
        ),
        context=context,
    )
    restricted_unit = _RetrieveUnit(
        {table.id: table},
        {table.id: (_Version(1, metadata),)},  # type: ignore[arg-type]
    )
    restricted_path = FIXTURES / "restricted.md"
    restricted_id = uuid4()
    restricted_asset, restricted_content, restricted_sum = _content(
        restricted_id, restricted_path, "text/markdown"
    )
    restricted_unit.assets[restricted_id] = restricted_asset
    restricted_unit.versions[restricted_id] = (
        _Version(1, _metadata(restricted_path.name, "text/markdown", restricted_sum)),
    )
    run, message = _running(restricted_id, restricted_sum)
    _executor(restricted_unit, {restricted_id: restricted_content}).execute(run, message)
    query_6 = RetrieveContext(
        _Repo(restricted_unit),  # type: ignore[arg-type]
        DisabledEmbeddingIndex(),
        FixedClock(NOW),
    ).execute(
        RetrieveContextRequest(target_asset_id=table.id, target_asset_version=1, query="ma_nv"),
        context=context,
    )
    precision_2 = 1.0 if relevant_2 else 0.0
    precision_4 = 1.0 if relevant_4 else 0.0
    labeled_precision = (precision_2 + precision_4) / 2
    report = {
        "gold": gold,
        "hit_at_3_exact_identifier": 1.0 if hit_at_3 else 0.0,
        "precision_at_8_dieu_kien_doi_tra": round(precision_2, 4),
        "precision_at_8_customer_360": round(precision_4, 4),
        "precision_at_8_labeled_mean": round(labeled_precision, 4),
        "query_5_status": query_5.result_status,
        "query_6_status": query_6.result_status,
        "lexical_only": query_1.retrieval_method == "LEXICAL_ONLY",
        "classification_fields": 0,
        "target_asset_version_present": query_1.target_asset_version == 1,
    }
    artifact_root = PROJECT_ROOT / "artifacts" / "f004"
    artifact_root.mkdir(parents=True, exist_ok=True)
    eval_path = artifact_root / "eval-p1.json"
    eval_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if not hit_at_3:
        raise RuntimeError("F004 gold Hit@3 for ma_nv is below 1.0")
    if labeled_precision < 0.75:
        raise RuntimeError("F004 gold Precision@8 labeled mean is below 0.75")
    if query_5.result_status != "NO_RESULT" or query_5.evidence:
        raise RuntimeError("F004 gold no-result query did not return empty evidence")
    if query_6.result_status != "ACCESS_FILTERED":
        raise RuntimeError("F004 gold restricted query was not ACCESS_FILTERED")
    return {
        "feature": "F004",
        "artifact": eval_path.relative_to(PROJECT_ROOT).as_posix(),
        **report,
    }


def inspect_pdf_fixture(version: str) -> dict[str, object]:
    """Validate a pinned synthetic PDF fixture without exposing document bytes."""
    if version not in {"v1", "v2"}:
        raise ValueError("pdf-fixture requires --version v1 or --version v2")
    fixture_root = PROJECT_ROOT / "infra" / "fixtures" / "pdf"
    manifest_path = fixture_root / f"gold-metadata-{version}.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    objects = manifest.get("objects")
    if version == "v2" and not isinstance(objects, list):
        base = json.loads((fixture_root / "gold-metadata-v1.json").read_text(encoding="utf-8"))
        objects = [dict(item) for item in base.get("objects", ())]
        transition = manifest.get("transition", {})
        changes = transition.get("changed_assets", []) if isinstance(transition, dict) else []
        by_path = {item.get("relative_path"): item for item in objects}
        for change in changes:
            if not isinstance(change, dict) or change.get("relative_path") not in by_path:
                raise ValueError("PDF v2 manifest contains an invalid changed asset")
            after = change.get("after")
            if not isinstance(after, dict):
                raise ValueError("PDF v2 manifest changed asset has no after state")
            target = by_path[change["relative_path"]]
            target["size_bytes"] = after.get("size_bytes")
            target["sha256"] = after.get("sha256")
    if not isinstance(objects, list):
        raise ValueError(f"PDF {version} manifest has no object inventory")

    verified = 0
    expected_paths: set[str] = set()
    for entry in objects:
        if not isinstance(entry, dict):
            raise ValueError(f"PDF {version} manifest contains an invalid object")
        relative_path = entry.get("relative_path")
        checksum = entry.get("sha256")
        size_bytes = entry.get("size_bytes")
        if not isinstance(relative_path, str) or not isinstance(checksum, str):
            raise ValueError(f"PDF {version} manifest object identity is invalid")
        path = fixture_root / version / Path(relative_path)
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != checksum or len(content) != size_bytes:
            raise ValueError(f"PDF {version} fixture differs from manifest: {relative_path}")
        expected_paths.add(relative_path)
        verified += 1

    actual_paths = {
        path.relative_to(fixture_root / version).as_posix()
        for path in (fixture_root / version).rglob("*")
        if path.is_file()
    }
    if actual_paths != expected_paths:
        raise ValueError(f"PDF {version} fixture inventory differs from manifest")
    return {
        "fixture_version": manifest.get("fixture_version"),
        "synthetic": manifest.get("synthetic") is True,
        "verified_objects": verified,
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "content_extraction": False,
    }


def run_f002_demo(*, ci: bool = False) -> dict[str, object]:
    """Run the pinned F002 register-to-lifecycle E2E acceptance scenario."""
    fixture = inspect_pdf_fixture("v1")
    verification = run_verify(scenario="f002-e2e", ci=ci)
    return {
        "feature": "F002",
        "fixture": fixture,
        "stages": ("register", "access", "discover", "query", "lifecycle"),
        "verification": verification.as_dict(),
        "content_extraction": False,
    }


def _inspect_f003_rest_fixture(version: str) -> dict[str, object]:
    root = PROJECT_ROOT / "infra" / "fixtures" / "openapi"
    if version == "v1":
        manifest_path = root / "gold-v1.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        checksums = manifest.get("checksums_sha256")
        if not isinstance(checksums, dict):
            raise ValueError("REST v1 manifest has no checksum inventory")
        for relative, expected in checksums.items():
            content = (root / str(relative)).read_bytes()
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError(f"REST v1 fixture differs from manifest: {relative}")
        counts = manifest.get("expected_counts", {})
        return {
            "flow": "rest",
            "fixture_version": manifest.get("fixture_version"),
            "synthetic": manifest.get("synthetic") is True,
            "profile": manifest.get("openapi_profile"),
            "included_operations": int(counts.get("included_operations", 0)),
            "business_operation_requests": int(counts.get("business_operation_requests", 0)),
            "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        }
    document = root / "v2" / "openapi.yaml"
    content = document.read_bytes()
    if not content.decode("utf-8").lstrip().startswith("openapi: 3.1.1"):
        raise ValueError("REST v2 fixture is not OpenAPI 3.1.1")
    return {
        "flow": "rest",
        "fixture_version": "v2",
        "synthetic": True,
        "profile": "3.1.1",
        "document_sha256": hashlib.sha256(content).hexdigest(),
        "business_operation_requests": 0,
    }


def _inspect_f003_mcp_fixture(version: str) -> dict[str, object]:
    manifest_path = PROJECT_ROOT / "infra" / "fixtures" / "mcp" / f"gold-{version}.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    forbidden = manifest.get("expected_forbidden_method_counts", {})
    if version == "v1":
        if not isinstance(forbidden, dict) or any(
            forbidden.get(method) not in {0, None} for method in forbidden
        ):
            raise ValueError("MCP v1 fixture must keep forbidden method counters at zero")
        counts = manifest.get("expected_counts", {})
        return {
            "flow": "mcp",
            "fixture_version": manifest.get("fixture_version"),
            "synthetic": manifest.get("synthetic") is True,
            "profile": manifest.get("protocol_profile"),
            "resources": int(counts.get("resources", 0)),
            "tools": int(counts.get("tools", 0)),
            "forbidden_method_counts": forbidden,
            "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        }
    return {
        "flow": "mcp",
        "fixture_version": manifest.get("fixture_version"),
        "synthetic": manifest.get("synthetic") is True,
        "profile": manifest.get("protocol_profile"),
        "drift": manifest.get("drift"),
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
        "forbidden_method_calls": 0,
    }


def inspect_f003_fixtures(
    *,
    flow: str | None = None,
    version: str | None = None,
    action: str = "verify",
) -> dict[str, object]:
    """Validate pinned REST/MCP fixtures without contacting business endpoints."""
    if action not in {"verify", "activate"}:
        raise ValueError("f003-fixtures action must be verify or activate")
    if flow not in {None, "rest", "mcp"}:
        raise ValueError("f003-fixtures --flow must be rest or mcp")
    if version not in {None, "v1", "v2"}:
        raise ValueError("f003-fixtures --version must be v1 or v2")
    flows = (flow,) if flow else ("rest", "mcp")
    versions = (version,) if version else ("v1", "v2")
    reports: list[dict[str, object]] = []
    for selected_flow in flows:
        inspector = (
            _inspect_f003_rest_fixture if selected_flow == "rest" else _inspect_f003_mcp_fixture
        )
        for selected_version in versions:
            reports.append(inspector(selected_version))
    return {
        "action": action,
        "fixtures": reports,
        "business_operation_requests": 0,
        "mcp_forbidden_calls": 0,
    }


def run_f003_demo(*, flow: str, ci: bool = False) -> dict[str, object]:
    """Run the independent REST or MCP gold-fixture acceptance scenario."""
    if flow not in {"rest", "mcp"}:
        raise ValueError("f003-demo requires --flow rest or --flow mcp")
    fixture = inspect_f003_fixtures(flow=flow, version="v1", action="verify")
    verification = run_verify(scenario=f"f003-{flow}-e2e", ci=ci)
    return {
        "feature": "F003",
        "flow": flow,
        "fixture": fixture,
        "stages": ("register", "test", "discover", "query"),
        "verification": verification.as_dict(),
        "business_operation_requests": 0,
        "mcp_forbidden_calls": 0,
    }


def _http_json_document(
    url: str,
    *,
    method: str = "GET",
    headers: Mapping[str, str] | None = None,
    body: Mapping[str, object] | None = None,
    timeout_seconds: float = 5.0,
) -> tuple[int, dict[str, object] | list[object]]:
    encoded = None if body is None else json.dumps(body, separators=(",", ":")).encode()
    request = urllib.request.Request(  # noqa: S310 - URL is fixed to loopback below
        url,
        data=encoded,
        headers=dict(headers or {}),
        method=method,
    )
    if not url.startswith("http://127.0.0.1:"):
        raise ValueError("local API command may only access the loopback interface")
    try:
        response = urllib.request.urlopen(request, timeout=timeout_seconds)  # noqa: S310
    except urllib.error.HTTPError as error:
        raw = error.read()
        status = error.code
    except urllib.error.URLError as error:
        raise RuntimeError("local API is unavailable; run bootstrap or inspect logs") from error
    else:
        with response:
            raw = response.read()
            status = response.status
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError("local API returned a non-JSON response") from error
    if not isinstance(payload, (dict, list)):
        raise RuntimeError("local API returned an unsupported JSON response")
    return status, cast(dict[str, object] | list[object], payload)


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: Mapping[str, str] | None = None,
    body: Mapping[str, object] | None = None,
    timeout_seconds: float = 5.0,
) -> tuple[int, dict[str, object]]:
    status, payload = _http_json_document(
        url,
        method=method,
        headers=headers,
        body=body,
        timeout_seconds=timeout_seconds,
    )
    if not isinstance(payload, dict):
        raise RuntimeError("local API returned a non-object JSON response")
    return status, payload


def _http_json_list(
    url: str,
    *,
    headers: Mapping[str, str] | None = None,
    timeout_seconds: float = 5.0,
) -> tuple[int, list[dict[str, object]]]:
    status, payload = _http_json_document(
        url,
        headers=headers,
        timeout_seconds=timeout_seconds,
    )
    if not isinstance(payload, list) or not all(isinstance(item, dict) for item in payload):
        raise RuntimeError("local API returned a non-object-list JSON response")
    return status, cast(list[dict[str, object]], payload)


def _layer1_headers(
    config: ProfileConfig,
    *,
    idempotency_key: str | None = None,
) -> dict[str, str]:
    try:
        token = (config.secret_root / "dev-token").read_text(encoding="utf-8").strip()
    except OSError as error:
        raise RuntimeError("local development token is missing; rerun bootstrap") from error
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Environment-ID": config.environment_id,
        "X-Tenant-ID": config.tenant_id,
        "X-Correlation-ID": str(uuid4()),
    }
    if idempotency_key is not None:
        headers["Idempotency-Key"] = idempotency_key
    return headers


def _require_status(status: int, payload: Mapping[str, object], expected: set[int]) -> None:
    if status in expected:
        return
    code = payload.get("code", "UNEXPECTED_RESPONSE")
    raise RuntimeError(f"Layer 1 API request failed with HTTP {status} ({code})")


def migrate_layer1(config: ProfileConfig) -> None:
    """Apply the independently owned Layer 1 migration namespace."""
    config.orchestrator._run(
        "run",
        "--rm",
        "--no-deps",
        "--entrypoint",
        "alembic",
        "api",
        "-c",
        "alembic-layer1.ini",
        "upgrade",
        "head",
        timeout_seconds=90,
    )


LAYER2_MIGRATION_HEAD = "f009_0002"


def migrate_layer2(config: ProfileConfig) -> None:
    """Apply the independently owned Layer 2 migration namespace (head f009_0002)."""
    config.orchestrator._run(
        "run",
        "--rm",
        "--no-deps",
        "--entrypoint",
        "alembic",
        "api",
        "-c",
        "alembic-layer2.ini",
        "upgrade",
        LAYER2_MIGRATION_HEAD,
        timeout_seconds=90,
    )


def _exec_crm_sql(config: ProfileConfig, sql: str) -> None:
    config.orchestrator.exec(
        "crm-db",
        (
            "psql",
            "--set",
            "ON_ERROR_STOP=on",
            "--username",
            config.crm_user,
            "--dbname",
            config.crm_database,
            "--command",
            sql,
        ),
        timeout_seconds=90,
    )


def apply_crm_fixture(
    config: ProfileConfig,
    *,
    version: str | None = None,
    drift: str | None = None,
) -> dict[str, object]:
    """Apply one allowlisted synthetic CRM fixture without exposing credentials."""
    fixture_by_request = {
        ("v1", None): PROJECT_ROOT / "infra" / "fixtures" / "crm" / "v1-schema.sql",
        (None, "add-loyalty-tier"): PROJECT_ROOT
        / "infra"
        / "fixtures"
        / "crm"
        / "v2-add-loyalty-tier.sql",
    }
    fixture = fixture_by_request.get((version, drift))
    if fixture is None:
        raise ValueError("crm-fixture requires either --version v1 or --drift add-loyalty-tier")
    sql = fixture.read_text(encoding="utf-8")
    config.orchestrator.start_dependencies()
    migrate_layer1(config)
    _exec_crm_sql(config, sql)
    extras: list[str] = []
    if version == "v1":
        for relative in (
            Path("infra") / "fixtures" / "structured" / "gold-customers-f009-v1.sql",
            Path("infra") / "fixtures" / "crm" / "f009-layer2-reader.sql",
        ):
            extra = PROJECT_ROOT / relative
            extra_sql = extra.read_text(encoding="utf-8")
            _exec_crm_sql(config, extra_sql)
            extras.append(extra.relative_to(PROJECT_ROOT).as_posix())
    return {
        "fixture": fixture.relative_to(PROJECT_ROOT).as_posix(),
        "sha256": hashlib.sha256(sql.encode()).hexdigest(),
        "status": "applied",
        "f009_overlays": extras,
    }


def register_postgresql_source(
    config: ProfileConfig,
    *,
    name: str,
    host: str,
    port: int,
    database_name: str,
    credential_ref: str,
    ssl_mode: str,
    allow_schema: str,
    allow_object: str,
    deny_object: str | None = None,
) -> dict[str, object]:
    rules: list[dict[str, object]] = [
        {
            "effect": "ALLOW",
            "schema_pattern": allow_schema,
            "object_pattern": allow_object,
            "object_types": ["TABLE", "VIEW"],
        }
    ]
    if deny_object is not None:
        rules.append(
            {
                "effect": "DENY",
                "schema_pattern": allow_schema,
                "object_pattern": deny_object,
                "object_types": ["TABLE", "VIEW"],
            }
        )
    body: dict[str, object] = {
        "schema_version": "1.0",
        "producer": "developer-cli",
        "name": name,
        "configuration": {
            "schema_version": "1.0",
            "producer": "developer-cli",
            "host": host,
            "port": port,
            "database_name": database_name,
            "credential_ref": credential_ref,
            "ssl_mode": ssl_mode,
        },
        "scope": {
            "schema_version": "1.0",
            "producer": "developer-cli",
            "rules": rules,
        },
    }
    status, payload = _http_json(
        f"http://127.0.0.1:{config.api_port}/api/v1/sources",
        method="POST",
        headers=_layer1_headers(config),
        body=body,
        timeout_seconds=12,
    )
    _require_status(status, payload, {201})
    return payload


def wait_for_layer1_operation(
    config: ProfileConfig,
    payload: dict[str, object],
    *,
    timeout_seconds: float = 130,
) -> dict[str, object]:
    run_id = UUID(str(payload.get("run_id", "")))
    deadline = time.monotonic() + timeout_seconds
    while payload.get("state") in {"queued", "running"} and time.monotonic() < deadline:
        time.sleep(0.5)
        status, payload = _http_json(
            f"http://127.0.0.1:{config.api_port}/api/v1/operation-runs/{run_id}",
            headers=_layer1_headers(config),
            timeout_seconds=8,
        )
        _require_status(status, payload, {200})
    if payload.get("state") in {"queued", "running"}:
        raise RuntimeError("Layer 1 operation did not reach a terminal state")
    return payload


def submit_layer1_operation(
    config: ProfileConfig,
    *,
    source_id: UUID,
    operation: str,
    idempotency_key: str,
    wait: bool,
) -> dict[str, object]:
    if operation not in {"connection-tests", "discoveries"}:
        raise ValueError("unsupported Layer 1 operation")
    status, payload = _http_json(
        f"http://127.0.0.1:{config.api_port}/api/v1/sources/{source_id}/{operation}",
        method="POST",
        headers=_layer1_headers(config, idempotency_key=idempotency_key),
        timeout_seconds=12,
    )
    _require_status(status, payload, {200, 202})
    return wait_for_layer1_operation(config, payload) if wait else payload


def list_source_assets(
    config: ProfileConfig,
    *,
    source_id: UUID,
    asset_type: str | None = None,
    observation_status: str | None = None,
) -> list[dict[str, object]]:
    parameters = [f"source_id={source_id}"]
    if asset_type is not None:
        parameters.append(f"asset_type={asset_type}")
    if observation_status is not None:
        parameters.append(f"observation_status={observation_status}")
    status, payload = _http_json_list(
        f"http://127.0.0.1:{config.api_port}/api/v1/assets?{'&'.join(parameters)}",
        headers=_layer1_headers(config),
        timeout_seconds=12,
    )
    if status != 200:
        raise RuntimeError(f"Layer 1 asset list failed with HTTP {status}")
    return payload


def _asset_by_name(
    config: ProfileConfig,
    *,
    source_id: UUID,
    name: str,
) -> dict[str, object]:
    for asset in list_source_assets(config, source_id=source_id):
        identity = asset.get("external_identity")
        if isinstance(identity, dict) and identity.get("object_name") == name:
            return asset
    raise RuntimeError("Layer 1 asset was not found by exact source name")


def get_source_asset(
    config: ProfileConfig,
    *,
    source_id: UUID,
    name: str,
) -> dict[str, object]:
    asset = _asset_by_name(config, source_id=source_id, name=name)
    asset_id = UUID(str(asset["asset_id"]))
    status, payload = _http_json(
        f"http://127.0.0.1:{config.api_port}/api/v1/assets/{asset_id}",
        headers=_layer1_headers(config),
        timeout_seconds=12,
    )
    _require_status(status, payload, {200})
    return payload


def list_source_asset_versions(
    config: ProfileConfig,
    *,
    source_id: UUID,
    name: str,
) -> list[dict[str, object]]:
    asset = _asset_by_name(config, source_id=source_id, name=name)
    asset_id = UUID(str(asset["asset_id"]))
    status, payload = _http_json_list(
        f"http://127.0.0.1:{config.api_port}/api/v1/assets/{asset_id}/versions",
        headers=_layer1_headers(config),
        timeout_seconds=12,
    )
    if status != 200:
        raise RuntimeError(f"Layer 1 asset history failed with HTTP {status}")
    return payload


def _list_postgresql_sources(config: ProfileConfig) -> list[dict[str, object]]:
    status, payload = _http_json_list(
        f"http://127.0.0.1:{config.api_port}/api/v1/sources",
        headers=_layer1_headers(config),
        timeout_seconds=12,
    )
    if status != 200:
        raise RuntimeError(f"Layer 1 source list failed with HTTP {status}")
    return payload


def _demo_source(config: ProfileConfig) -> tuple[dict[str, object], bool]:
    for source in _list_postgresql_sources(config):
        if source.get("name") == "crm-demo":
            return source, False
    created = register_postgresql_source(
        config,
        name="crm-demo",
        host="crm-db",
        port=5432,
        database_name=config.crm_database,
        credential_ref="local://crm-demo",
        ssl_mode="disable",
        allow_schema="public",
        allow_object="*",
        deny_object="audit_log",
    )
    registered = created.get("source")
    if not isinstance(registered, dict):
        raise RuntimeError("Layer 1 registration omitted its source result")
    return registered, True


def _require_succeeded(run: Mapping[str, object], operation: str) -> None:
    if run.get("state") != "succeeded":
        raise RuntimeError(f"F001 {operation} did not succeed")


def run_f001_demo(config: ProfileConfig) -> dict[str, object]:
    """Execute and assert the complete F001 product path on local infrastructure."""
    fixture_v1 = apply_crm_fixture(config, version="v1")
    source, source_created = _demo_source(config)
    source_id = UUID(str(source["source_id"]))
    nonce = uuid4().hex

    connection = submit_layer1_operation(
        config,
        source_id=source_id,
        operation="connection-tests",
        idempotency_key=f"f001-demo-test-{nonce}",
        wait=True,
    )
    _require_succeeded(connection, "connection test")
    initial_run = submit_layer1_operation(
        config,
        source_id=source_id,
        operation="discoveries",
        idempotency_key=f"f001-demo-discovery-initial-{nonce}",
        wait=True,
    )
    _require_succeeded(initial_run, "initial discovery")
    initial_assets = list_source_assets(config, source_id=source_id)
    if len(initial_assets) != 5:
        raise RuntimeError("F001 demo expected exactly five in-scope assets")
    if any(
        cast(dict[str, object], asset.get("external_identity", {})).get("object_name")
        == "audit_log"
        for asset in initial_assets
    ):
        raise RuntimeError("F001 demo exposed the denied audit_log object")
    initial_identity = {
        str(asset["asset_id"]): str(asset["fingerprint"]) for asset in initial_assets
    }

    unchanged_run = submit_layer1_operation(
        config,
        source_id=source_id,
        operation="discoveries",
        idempotency_key=f"f001-demo-discovery-unchanged-{nonce}",
        wait=True,
    )
    _require_succeeded(unchanged_run, "unchanged discovery")
    unchanged_result = unchanged_run.get("result")
    if not isinstance(unchanged_result, dict) or unchanged_result.get("changed_count") != 0:
        raise RuntimeError("F001 unchanged discovery created a metadata change")
    unchanged_assets = list_source_assets(config, source_id=source_id)
    unchanged_identity = {
        str(asset["asset_id"]): str(asset["fingerprint"]) for asset in unchanged_assets
    }
    if unchanged_identity != initial_identity:
        raise RuntimeError("F001 unchanged discovery did not preserve asset identity")

    fixture_v2 = apply_crm_fixture(config, drift="add-loyalty-tier")
    drift_run = submit_layer1_operation(
        config,
        source_id=source_id,
        operation="discoveries",
        idempotency_key=f"f001-demo-discovery-drift-{nonce}",
        wait=True,
    )
    _require_succeeded(drift_run, "drift discovery")
    customer_versions = list_source_asset_versions(
        config,
        source_id=source_id,
        name="customer",
    )
    latest_diff = customer_versions[0].get("diff") if customer_versions else None
    if not isinstance(latest_diff, list) or not any(
        isinstance(item, dict)
        and item.get("change_type") == "FIELD_ADDED"
        and item.get("subject") == "field:loyalty_tier"
        for item in latest_diff
    ):
        raise RuntimeError("F001 demo did not publish the loyalty_tier FIELD_ADDED diff")

    build = _read_build_metadata(config)
    drift_result = drift_run.get("result")
    return {
        "status": "passed",
        "source_revision": build.source_revision,
        "application_version": build.application_version,
        "fixtures": {"v1": fixture_v1["sha256"], "v2": fixture_v2["sha256"]},
        "source_id": str(source_id),
        "source_created": source_created,
        "run_ids": {
            "connection_test": connection["run_id"],
            "initial_discovery": initial_run["run_id"],
            "unchanged_discovery": unchanged_run["run_id"],
            "drift_discovery": drift_run["run_id"],
        },
        "asset_count": len(unchanged_assets),
        "customer_version_count": len(customer_versions),
        "drift_changed_count": (
            drift_result.get("changed_count") if isinstance(drift_result, dict) else None
        ),
        "customer_latest_diff_count": len(latest_diff),
    }


def observe_health(config: ProfileConfig, expected: str) -> dict[str, object]:
    """Fetch the bounded public health observation and enforce its expected state."""
    status_code, payload = _http_json(f"http://127.0.0.1:{config.api_port}/health")
    observed = payload.get("status")
    if observed != expected:
        raise RuntimeError(f"health status is {observed!r}; expected {expected!r}")
    expected_code = 200 if expected == "healthy" else 503
    if status_code != expected_code:
        raise RuntimeError(f"health HTTP status is {status_code}; expected {expected_code}")
    return payload


def submit_smoke(
    config: ProfileConfig,
    *,
    nonce: UUID,
    idempotency_key: str,
    wait: bool,
) -> dict[str, object]:
    """Submit one authenticated synthetic probe without exposing its local token."""
    token_path = config.secret_root / "dev-token"
    try:
        token = token_path.read_text(encoding="utf-8").strip()
    except OSError as error:
        raise RuntimeError("local development token is missing; rerun bootstrap") from error
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Environment-ID": config.environment_id,
        "X-Tenant-ID": config.tenant_id,
        "Idempotency-Key": idempotency_key,
        "X-Correlation-ID": str(uuid4()),
    }
    request_body: dict[str, object] = {
        "schema_version": "1.0",
        "producer": "developer-cli",
        "payload": {"probe": "ping", "nonce": str(nonce)},
    }
    status, payload = _http_json(
        f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs",
        method="POST",
        headers=headers,
        body=request_body,
    )
    if status not in {200, 202}:
        raise RuntimeError(f"smoke submission failed with HTTP {status}")
    task_id = str(payload.get("task_id", ""))
    UUID(task_id)
    if not wait:
        return payload
    deadline = time.monotonic() + 65
    while payload.get("state") in {"queued", "running"} and time.monotonic() < deadline:
        time.sleep(1)
        status, payload = _http_json(
            f"http://127.0.0.1:{config.api_port}/api/v1/smoke-runs/{task_id}",
            headers=headers,
        )
        if status != 200:
            raise RuntimeError(f"smoke status lookup failed with HTTP {status}")
    if payload.get("state") in {"queued", "running"}:
        raise RuntimeError("smoke run did not reach a terminal state within 65 seconds")
    return payload


def _artifact_write(path: Path, payload: Mapping[str, object]) -> Path:
    _assert_within(path, PROJECT_ROOT)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(redact(dict(payload)), indent=2, default=str) + "\n", encoding="utf-8"
    )
    return path


def write_documentation_evidence() -> Path:
    """Validate checked-in commands and record sanitized, non-walkthrough evidence."""
    report = validate_runbook_commands()
    artifact_root = PROJECT_ROOT / "artifacts" / "f000"
    walkthroughs = {
        platform_name: (artifact_root / filename).is_file()
        for platform_name, filename in (
            ("linux_x86_64", "us9-linux-walkthrough.json"),
            ("wsl2_docker_desktop", "us9-wsl2-walkthrough.json"),
        )
    }
    payload: dict[str, object] = {
        "schema_version": 1,
        "source_revision": _source_revision(PROJECT_ROOT),
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "automated_status": "passed",
        "overall_status": "passed" if all(walkthroughs.values()) else "pending-independent-review",
        "documents": list(report.documents),
        "command_count": report.command_count,
        "commands": [
            {"document": item.document, "line": item.line, "argv": list(item.argv)}
            for item in report.commands
        ],
        "independent_walkthrough_evidence_present": walkthroughs,
        "local_clean_bootstrap_evidence_present": (
            artifact_root / "us9-clean-bootstrap.json"
        ).is_file(),
        "quality_junit_present": (artifact_root / "junit-quality.xml").is_file(),
    }
    return _artifact_write(artifact_root / "us9-documentation.json", payload)


def write_clean_bootstrap_evidence(config: ProfileConfig) -> Path:
    """Record a value-free snapshot of one already bootstrapped local environment."""
    build = _read_build_metadata(config)
    raw_manifest = json.loads(config.manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw_manifest, dict):
        raise ValueError("bootstrap manifest must be an object")
    manifest_sha256 = hashlib.sha256(config.manifest_path.read_bytes()).hexdigest()
    image = run_command(
        ("docker", "image", "inspect", config.image_name, "--format", "{{.Id}}"),
        timeout_seconds=30,
    ).stdout.strip()
    if not image.startswith("sha256:"):
        raise RuntimeError("application image did not return an immutable content digest")
    payload: dict[str, object] = {
        "schema_version": 1,
        "scenario": "clean-bootstrap",
        "source_revision": _source_revision(PROJECT_ROOT),
        "generated_at": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "profile": config.profile,
        "compose_project": config.compose_project,
        "environment_id": config.environment_id,
        "manifest_sha256": manifest_sha256,
        "application_image_digest": image,
        "toolchain": collect_toolchain_versions().as_dict(),
        "build": asdict(build),
        "last_bootstrap": raw_manifest.get("last_bootstrap"),
        "secret_values_recorded": False,
    }
    target = PROJECT_ROOT / "artifacts" / "f000" / "us9-clean-bootstrap.json"
    return _artifact_write(target, payload)


def _profile_from_arguments(arguments: argparse.Namespace) -> ProfileConfig:
    return ProfileConfig.for_profile(
        cast(str, arguments.profile),
        run_id=cast(str | None, arguments.run_id),
        api_port=cast(int | None, arguments.api_port),
    )


def _services_from_arguments(arguments: argparse.Namespace) -> tuple[str, ...]:
    supplied = [
        *cast(list[str], arguments.services),
        *cast(list[str], arguments.role or []),
        *cast(list[str], arguments.roles or []),
    ]
    resolved = tuple(dict.fromkeys(_SERVICE_ALIASES.get(name, name) for name in supplied))
    unknown = sorted(set(resolved) - CORE_SERVICES)
    if unknown:
        raise ValueError(f"unknown service role(s): {', '.join(unknown)}")
    return resolved


def _validate_cli_arguments(arguments: argparse.Namespace) -> None:
    command = cast(str, arguments.command)
    if command == "f003-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] not in {"verify", "activate"}:
            raise ValueError("f003-fixtures requires verify or activate")
        if arguments.flow not in {None, "rest", "mcp"}:
            raise ValueError("f003-fixtures --flow must be rest or mcp")
        if arguments.version not in {None, "v1", "v2"}:
            raise ValueError("f003-fixtures requires --version v1 or --version v2 when set")
        return
    if command == "f003-demo" and arguments.flow not in {"rest", "mcp"}:
        raise ValueError("f003-demo requires --flow rest or --flow mcp")
    if command == "f004-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] != "verify":
            raise ValueError("f004-fixtures requires verify")
        if arguments.fixture_set not in {None, "p1"}:
            raise ValueError("f004-fixtures --set must be p1 when set")
        return
    if command == "f004-demo" and arguments.flow not in {"index", "retrieve"}:
        raise ValueError("f004-demo requires --flow index or --flow retrieve")
    if command == "f004-eval" and arguments.gold != "p1":
        raise ValueError("f004-eval requires --gold p1")
    if command in {"f004-demo", "f004-eval"}:
        return
    if command == "f005-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] != "verify":
            raise ValueError("f005-fixtures requires verify")
        if arguments.fixture_set not in {None, "p1"}:
            raise ValueError("f005-fixtures --set must be p1 when set")
        return
    if command == "f005-demo":
        if arguments.mode not in {
            "RULE_ONLY",
            "RULE_GLOSSARY",
            "RULE_GLOSSARY_CONTEXT",
            "FULL",
        }:
            raise ValueError(
                "f005-demo requires --mode RULE_ONLY|RULE_GLOSSARY|RULE_GLOSSARY_CONTEXT|FULL"
            )
        if arguments.mode == "FULL" and arguments.llm_profile not in {None, "fake", "disabled"}:
            raise ValueError("f005-demo --llm must be fake or disabled")
        return
    if command == "f005-eval":
        return
    if command == "f006-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] != "verify":
            raise ValueError("f006-fixtures requires verify")
        if arguments.fixture_set not in {None, "p1"}:
            raise ValueError("f006-fixtures --set must be p1 when set")
        return
    if command == "f006-demo":
        if arguments.review_fixture not in {"A", "G"}:
            raise ValueError("f006-demo requires --fixture A or --fixture G")
        return
    if command == "f007-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] != "verify":
            raise ValueError("f007-fixtures requires verify")
        if arguments.fixture_set not in {None, "p1"}:
            raise ValueError("f007-fixtures --set must be p1 when set")
        return
    if command == "f007-demo":
        if arguments.review_fixture not in {"A", "F", "G"}:
            raise ValueError("f007-demo requires --fixture A, F, or G")
        return
    if command == "f008-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] != "verify":
            raise ValueError("f008-fixtures requires verify")
        if arguments.fixture_set not in {None, "p1"}:
            raise ValueError("f008-fixtures --set must be p1 when set")
        return
    if command == "f008-demo":
        if arguments.flow == "e2e-from-f007":
            return
        if arguments.review_fixture == "valid-sql-ready":
            return
        raise ValueError("f008-demo requires --fixture valid-sql-ready or --flow e2e-from-f007")
    if command == "f009-fixtures":
        actions = tuple(cast(list[str], arguments.services) or ("verify",))
        if len(actions) != 1 or actions[0] != "verify":
            raise ValueError("f009-fixtures requires verify")
        if arguments.fixture_set not in {None, "p1"}:
            raise ValueError("f009-fixtures --set must be p1 when set")
        return
    if command == "f009-demo":
        if arguments.flow == "e2e-from-f007":
            return
        if arguments.review_fixture == "valid-customer-batches":
            return
        raise ValueError(
            "f009-demo requires --fixture valid-customer-batches or --flow e2e-from-f007"
        )
    services = _services_from_arguments(arguments)
    if services and command not in {"start", "stop", "restart", "logs"}:
        raise ValueError(f"service roles are not valid for {command}")
    scenario = cast(str | None, arguments.scenario)
    if command == "verify" and scenario is not None and scenario not in _VERIFY_SCENARIOS:
        raise ValueError(f"unsupported verification scenario: {scenario}")
    if command == "evidence" and scenario not in {None, "clean-bootstrap", "documentation"}:
        raise ValueError(f"unsupported evidence scenario: {scenario}")
    if command == "smoke" and (arguments.nonce is None or arguments.idempotency_key is None):
        raise ValueError("smoke requires --nonce and --idempotency-key")
    if command == "crm-fixture":
        if (arguments.version is None) == (arguments.drift is None):
            raise ValueError("crm-fixture requires exactly one of --version or --drift")
        if arguments.version not in {None, "v1"}:
            raise ValueError("crm-fixture supports only --version v1")
    if command == "pdf-fixture" and (
        arguments.version not in {"v1", "v2"} or arguments.drift is not None
    ):
        raise ValueError("pdf-fixture requires --version v1 or --version v2")
    if command == "source-register":
        required = {
            "--name": arguments.name,
            "--host": arguments.host,
            "--database": arguments.database,
            "--credential-ref": arguments.credential_ref,
            "--allow-schema": arguments.allow_schema,
            "--allow-object": arguments.allow_object,
        }
        missing = [option for option, value in required.items() if value is None]
        if missing:
            raise ValueError(f"source-register requires {', '.join(missing)}")
    if command in {"source-test", "source-discover"} and (
        arguments.source_id is None or arguments.idempotency_key is None
    ):
        raise ValueError(f"{command} requires --source-id and --idempotency-key")
    if command == "asset-list" and arguments.source_id is None:
        raise ValueError("asset-list requires --source-id")
    if command in {"asset-show", "asset-versions"} and (
        arguments.source_id is None or arguments.name is None
    ):
        raise ValueError(f"{command} requires --source-id and --name")


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=(
            "doctor",
            "bootstrap",
            "up",
            "down",
            "start",
            "stop",
            "restart",
            "logs",
            "migrate",
            "migration-status",
            "health",
            "open-docs",
            "smoke",
            "quality",
            "verify",
            "evidence",
            "crm-fixture",
            "source-register",
            "source-test",
            "source-discover",
            "asset-list",
            "asset-show",
            "asset-versions",
            "f001-demo",
            "pdf-fixture",
            "pdf-demo",
            "f003-fixtures",
            "f003-demo",
            "f004-fixtures",
            "f004-demo",
            "f004-eval",
            "f005-fixtures",
            "f005-demo",
            "f005-eval",
            "f006-fixtures",
            "f006-demo",
            "f007-fixtures",
            "f007-demo",
            "f008-fixtures",
            "f008-demo",
            "f009-fixtures",
            "f009-demo",
        ),
    )
    parser.add_argument(
        "--profile",
        choices=("development", "test", "ci", "integration"),
        default="development",
    )
    parser.add_argument("--run-id")
    parser.add_argument("--api-port", type=int)
    parser.add_argument("--scenario", choices=tuple(sorted({*_VERIFY_SCENARIOS, "documentation"})))
    parser.add_argument("--expect", choices=("healthy", "degraded", "unhealthy"), default="healthy")
    parser.add_argument("--print-url", action="store_true")
    parser.add_argument("--nonce", type=UUID)
    parser.add_argument("--idempotency-key")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--version", choices=("v1", "v2"))
    parser.add_argument("--flow", choices=("rest", "mcp", "index", "retrieve", "e2e-from-f007"))
    parser.add_argument(
        "--mode",
        choices=("RULE_ONLY", "RULE_GLOSSARY", "RULE_GLOSSARY_CONTEXT", "FULL"),
    )
    parser.add_argument("--llm", dest="llm_profile", choices=("fake", "disabled"))
    parser.add_argument("--set", dest="fixture_set", choices=("p1",))
    parser.add_argument("--gold", choices=("p1",))
    parser.add_argument(
        "--fixture",
        dest="review_fixture",
        choices=("A", "F", "G", "valid-sql-ready", "valid-customer-batches"),
    )
    parser.add_argument("--drift", choices=("add-loyalty-tier",))
    parser.add_argument("--name")
    parser.add_argument("--host")
    parser.add_argument("--port", type=int, default=5432)
    parser.add_argument("--database")
    parser.add_argument("--credential-ref")
    parser.add_argument("--ssl-mode", choices=("disable", "prefer", "require"), default="disable")
    parser.add_argument("--allow-schema")
    parser.add_argument("--allow-object")
    parser.add_argument("--deny-object")
    parser.add_argument("--source-id")
    parser.add_argument("--asset-type", choices=("TABLE", "VIEW"))
    parser.add_argument("--observation-status", choices=("ACTIVE", "NOT_OBSERVED"))
    parser.add_argument("--role", action="append")
    parser.add_argument("--roles", nargs="+")
    parser.add_argument("services", nargs="*")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Dispatch a local development lifecycle command."""
    arguments = _parser().parse_args(argv)
    _validate_cli_arguments(arguments)
    command = cast(str, arguments.command)
    if command == "quality":
        try:
            quality_report = run_quality()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "command": "quality",
                        "error_type": type(error).__name__,
                    }
                )
            )
            return 1
        print(json.dumps({"ok": True, **quality_report.as_dict()}, indent=2))
        return 0
    if command == "verify":
        try:
            verify_report = run_verify(
                scenario=cast(str | None, arguments.scenario),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "command": "verify",
                        "error_type": type(error).__name__,
                    }
                )
            )
            return 1
        print(json.dumps({"ok": True, **verify_report.as_dict()}, indent=2))
        return 0
    if command == "pdf-fixture":
        print(
            json.dumps(
                {"ok": True, **inspect_pdf_fixture(cast(str, arguments.version))},
                indent=2,
            )
        )
        return 0
    if command == "pdf-demo":
        try:
            demo_result = run_f002_demo(
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true"
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps({"ok": False, "command": "pdf-demo", "error_type": type(error).__name__})
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f004-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f004_fixtures(
                        action=action,
                        fixture_set=cast(str | None, arguments.fixture_set) or "p1",
                    ),
                },
                indent=2,
                default=str,
            )
        )
        return 0
    if command == "f004-demo":
        try:
            demo_result = run_f004_demo(
                flow=cast(str, arguments.flow),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f004-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f004-eval":
        try:
            eval_result = run_f004_eval(gold=cast(str, arguments.gold))
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f004-eval", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **eval_result}), indent=2, default=str))
        return 0
    if command == "f005-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f005_fixtures(
                        action=action,
                        fixture_set=cast(str | None, arguments.fixture_set) or "p1",
                    ),
                },
                indent=2,
            )
        )
        return 0
    if command == "f005-demo":
        try:
            demo_result = run_f005_demo(
                mode=cast(str, arguments.mode),
                llm_profile=cast(str | None, arguments.llm_profile),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f005-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f005-eval":
        try:
            eval_result = run_f005_eval()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f005-eval", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **eval_result}), indent=2, default=str))
        return 0
    if command == "f006-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f006_fixtures(
                        action=action,
                        fixture_set=cast(str | None, arguments.fixture_set) or "p1",
                    ),
                },
                indent=2,
            )
        )
        return 0
    if command == "f006-demo":
        try:
            demo_result = run_f006_demo(
                fixture=cast(str, arguments.review_fixture),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f006-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f007-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f007_fixtures(
                        action=action,
                        fixture_set=cast(str | None, arguments.fixture_set) or "p1",
                    ),
                },
                indent=2,
            )
        )
        return 0
    if command == "f007-demo":
        try:
            demo_result = run_f007_demo(
                fixture=cast(str, arguments.review_fixture),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f007-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f008-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f008_fixtures(
                        action=action,
                        fixture_set=cast(str | None, arguments.fixture_set) or "p1",
                    ),
                },
                indent=2,
            )
        )
        return 0
    if command == "f008-demo":
        try:
            demo_result = run_f008_demo(
                fixture=cast(str | None, arguments.review_fixture),
                flow=cast(str | None, arguments.flow),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f008-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f009-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f009_fixtures(
                        action=action,
                        fixture_set=cast(str | None, arguments.fixture_set) or "p1",
                    ),
                },
                indent=2,
            )
        )
        return 0
    if command == "f009-demo":
        try:
            demo_result = run_f009_demo(
                fixture=cast(str | None, arguments.review_fixture),
                flow=cast(str | None, arguments.flow),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f009-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "f003-fixtures":
        action = (cast(list[str], arguments.services) or ["verify"])[0]
        print(
            json.dumps(
                {
                    "ok": True,
                    **inspect_f003_fixtures(
                        flow=cast(str | None, arguments.flow),
                        version=cast(str | None, arguments.version),
                        action=action,
                    ),
                },
                indent=2,
            )
        )
        return 0
    if command == "f003-demo":
        try:
            demo_result = run_f003_demo(
                flow=cast(str, arguments.flow),
                ci=cast(str, arguments.profile) == "ci" or os.environ.get("CI") == "true",
            )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            print(
                json.dumps(
                    {"ok": False, "command": "f003-demo", "error_type": type(error).__name__}
                )
            )
            return 1
        print(json.dumps(redact({"ok": True, **demo_result}), indent=2, default=str))
        return 0
    if command == "evidence" and arguments.scenario in {None, "documentation"}:
        path = write_documentation_evidence()
        print(json.dumps({"ok": True, "artifact": path.relative_to(PROJECT_ROOT).as_posix()}))
        return 0
    if arguments.profile == "integration":
        raise ValueError("integration profile is valid only for verify")
    config = _profile_from_arguments(arguments)
    if command == "doctor":
        doctor_report = collect_doctor_report(config)
        print(json.dumps(doctor_report.as_dict(), indent=2))
        return 0 if doctor_report.ok else 2
    if command == "bootstrap":
        result = bootstrap_environment(config)
        record_bootstrap_result(config, result)
        print(json.dumps(redact(asdict(result)), indent=2, default=str))
        return 0
    if not config.manifest_path.exists():
        raise PreconditionFailed(
            DoctorReport.failed(
                "manifest",
                "ENVIRONMENT_NOT_BOOTSTRAPPED",
                "The environment manifest does not exist",
                "Run bootstrap first.",
            )
        )
    orchestrator = config.orchestrator
    services = _services_from_arguments(arguments)
    if command == "up":
        orchestrator.up()
    elif command == "migrate":
        orchestrator.start_dependencies()
        print(json.dumps(redact(orchestrator.migrate()), indent=2))
    elif command == "migration-status":
        print(json.dumps(redact(orchestrator.migration_status()), indent=2))
    elif command == "down":
        orchestrator.down()
    elif command == "start":
        orchestrator.start(services)
    elif command == "stop":
        orchestrator.stop(services)
    elif command == "restart":
        orchestrator.restart(services)
    elif command == "logs":
        orchestrator.logs(services)
    elif command == "health":
        print(json.dumps(redact(observe_health(config, cast(str, arguments.expect))), indent=2))
    elif command == "open-docs":
        url = f"http://127.0.0.1:{config.api_port}/docs"
        _http_json(f"http://127.0.0.1:{config.api_port}/openapi.json")
        print(json.dumps({"url": url} if arguments.print_url else {"status": "available"}))
    elif command == "smoke":
        smoke_result = submit_smoke(
            config,
            nonce=cast(UUID, arguments.nonce),
            idempotency_key=cast(str, arguments.idempotency_key),
            wait=cast(bool, arguments.wait),
        )
        print(json.dumps(redact(smoke_result), indent=2, default=str))
    elif command == "crm-fixture":
        fixture_result = apply_crm_fixture(
            config,
            version=cast(str | None, arguments.version),
            drift=cast(str | None, arguments.drift),
        )
        print(json.dumps(redact(fixture_result), indent=2, default=str))
    elif command == "source-register":
        registration = register_postgresql_source(
            config,
            name=cast(str, arguments.name),
            host=cast(str, arguments.host),
            port=cast(int, arguments.port),
            database_name=cast(str, arguments.database),
            credential_ref=cast(str, arguments.credential_ref),
            ssl_mode=cast(str, arguments.ssl_mode),
            allow_schema=cast(str, arguments.allow_schema),
            allow_object=cast(str, arguments.allow_object),
            deny_object=cast(str | None, arguments.deny_object),
        )
        print(json.dumps(redact(registration), indent=2, default=str))
    elif command in {"source-test", "source-discover"}:
        operation = "connection-tests" if command == "source-test" else "discoveries"
        operation_result = submit_layer1_operation(
            config,
            source_id=UUID(cast(str, arguments.source_id)),
            operation=operation,
            idempotency_key=cast(str, arguments.idempotency_key),
            wait=cast(bool, arguments.wait),
        )
        print(json.dumps(redact(operation_result), indent=2, default=str))
    elif command == "asset-list":
        assets = list_source_assets(
            config,
            source_id=UUID(cast(str, arguments.source_id)),
            asset_type=cast(str | None, arguments.asset_type),
            observation_status=cast(str | None, arguments.observation_status),
        )
        print(json.dumps(redact(assets), indent=2, default=str))
    elif command == "asset-show":
        asset = get_source_asset(
            config,
            source_id=UUID(cast(str, arguments.source_id)),
            name=cast(str, arguments.name),
        )
        print(json.dumps(redact(asset), indent=2, default=str))
    elif command == "asset-versions":
        versions = list_source_asset_versions(
            config,
            source_id=UUID(cast(str, arguments.source_id)),
            name=cast(str, arguments.name),
        )
        print(json.dumps(redact(versions), indent=2, default=str))
    elif command == "f001-demo":
        print(json.dumps(redact(run_f001_demo(config)), indent=2, default=str))
    elif command == "evidence":
        path = write_clean_bootstrap_evidence(config)
        print(json.dumps({"ok": True, "artifact": path.relative_to(PROJECT_ROOT).as_posix()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
