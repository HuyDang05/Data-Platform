"""Strict foundation environment configuration loaded before side effects."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Literal, Self
from urllib.parse import quote, urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

_IDENTIFIER_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
_DATABASE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


def _decode_key_file(raw: bytes) -> str:
    """Decode a one-line API key file written by any common Windows editor or shell.

    PowerShell 5.1 ``>`` writes UTF-16 with a BOM, Notepad and ``Out-File`` may add a
    UTF-8 BOM, and people often paste the key in quotes; none of that is part of the key.
    """
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        text = raw.decode("utf-16")
    else:
        text = raw.decode("utf-8-sig", errors="replace")
    return text.replace("﻿", "").strip().strip("\"'").strip()


class DatabaseIdentity(BaseModel):
    """Credential-free canonical identity of the foundation PostgreSQL database."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    host: str
    port: int = Field(ge=1, le=65535)
    database: str

    @field_validator("host")
    @classmethod
    def normalize_host(cls, value: str) -> str:
        normalized = value.strip().lower().rstrip(".")
        if not normalized or any(character.isspace() for character in normalized):
            raise ValueError("database host is invalid")
        return normalized

    @field_validator("database")
    @classmethod
    def normalize_database(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not _DATABASE_PATTERN.fullmatch(normalized):
            raise ValueError("database name is invalid")
        return normalized

    @property
    def canonical(self) -> tuple[str, int, str]:
        return (self.host, self.port, self.database)


class EnvironmentConfiguration(BaseSettings):
    """Validated foundation runtime settings with file-backed secrets only."""

    model_config = SettingsConfigDict(
        env_prefix="DATA_PLATFORM_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        frozen=True,
    )

    profile: Literal["development", "test", "ci", "checkpoint", "production_like"]
    environment_id: str
    tenant_id: str
    #: Deprecated, ignored: accepted only so older local .env files keep loading.
    compose_project: str | None = None
    bind_host: str
    api_port: int = Field(ge=1, le=65535)

    operational_identity: DatabaseIdentity
    operational_user: str = Field(min_length=1, max_length=63)
    secret_root: Path
    credential_store_root: Path | None = None
    operational_password_file: Path
    dev_token_file: Path
    broker_url: str | None = None
    broker_host: str | None = None
    broker_port: int | None = Field(default=None, ge=1, le=65535)
    broker_database: int | None = Field(default=None, ge=0, le=15)
    broker_user: str | None = Field(default=None, min_length=1, max_length=128)
    broker_password_file: Path | None = None
    broker_tls: bool | None = None

    # Every API/worker process owns an engine.  Keep each process to one
    # connection so the local multi-process profile fits Supabase session-mode
    # pool limits instead of multiplying SQLAlchemy's default 5+10 pool.
    database_pool_size: int = Field(default=1, ge=1, le=10)
    database_max_overflow: int = Field(default=0, ge=0, le=10)
    database_pool_timeout_seconds: float = Field(default=30.0, ge=1.0, le=120.0)
    database_pool_mode: Literal["session", "transaction"] = "session"
    # Establishing a TLS session to a remote pooler can legitimately exceed the
    # 2-second health-probe budget; workers must not fail a step for that.
    database_connect_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    broker_connection_timeout_seconds: float = Field(default=5.0, ge=1.0, le=30.0)
    broker_socket_timeout_seconds: float = Field(default=10.0, ge=2.0, le=60.0)

    health_check_timeout_seconds: float = 2.0
    health_overall_timeout_seconds: float = 5.0
    publish_timeout_seconds: float = 5.0
    smoke_deadline_seconds: float = 60.0
    worker_soft_limit_seconds: float = 5.0
    worker_hard_limit_seconds: float = 10.0
    broker_visibility_timeout_seconds: float = 14_400.0
    graceful_shutdown_seconds: float = 30.0
    max_execution_attempts: int = Field(default=3, ge=1, le=5)
    result_retention_hours: float = 24.0
    enable_google_drive_runtime: bool | None = None
    enable_layer2_runtime: bool = False
    layer2_content_root: Path | None = None
    enable_layer2_scheduler: bool = True
    layer2_recovery_interval_seconds: float = 10.0
    #: Liveness window of a running Layer 2 step: a crashed worker is detected after it.
    layer2_step_lease_seconds: int = Field(default=900, ge=30, le=7200)
    layer2_outbox_interval_seconds: float = 5.0
    layer2_artifact_store_endpoint: str | None = None
    layer2_artifact_store_bucket: str | None = Field(default=None, min_length=3, max_length=63)
    layer2_artifact_store_region: str | None = Field(default=None, min_length=1, max_length=64)
    layer2_artifact_store_access_key_id: str | None = Field(
        default=None, min_length=1, max_length=256
    )
    layer2_artifact_store_secret_key_file: Path | None = None
    layer2_encryption_master_key_file: Path | None = None
    layer2_encryption_key_version: str | None = Field(default=None, min_length=1, max_length=64)
    enable_layer2_durable_outbox: bool = False
    enable_layer2_production_index: bool = False
    enable_layer2_recovery_worker: bool = False
    enable_layer2_observability: bool = False
    enable_layer3_curated_runtime: bool = False
    layer3_curated_pool_size: int = Field(default=2, ge=1, le=20)
    layer3_curated_max_overflow: int = Field(default=2, ge=0, le=20)
    layer3_curated_page_limit: int = Field(default=500, ge=100, le=500)
    layer3_curated_statement_timeout_seconds: float = Field(default=30.0, ge=1.0, le=120.0)
    # L3-M04 catalog authority. It remains off until its independent migration is applied.
    enable_layer3_catalog_runtime: bool = False
    layer3_catalog_pool_size: int = Field(default=2, ge=1, le=20)
    layer3_catalog_max_overflow: int = Field(default=2, ge=0, le=20)
    layer3_catalog_cursor_secret_file: Path | None = None
    # L3-M04 periodic recovery (Celery beat): L2-M08 manifest sync, reconcile, outbox relay.
    enable_layer3_scheduler: bool = True
    layer3_sync_interval_seconds: float = Field(default=60.0, ge=5.0, le=3600.0)
    layer3_full_sync_interval_seconds: float = Field(default=3600.0, ge=60.0, le=86400.0)
    layer3_reconcile_interval_seconds: float = Field(default=60.0, ge=5.0, le=3600.0)
    layer3_outbox_interval_seconds: float = Field(default=30.0, ge=1.0, le=3600.0)
    #: Tenants whose published manifests are synced; empty means ``tenant_id`` only.
    layer3_sync_organization_ids: tuple[str, ...] = ()
    # L3-M02 Vector Index (pgvector). Off by default; HNSW stays off until CP00/CP04 gates pass.
    enable_layer3_vector_runtime: bool = False
    layer3_vector_pool_size: int = Field(default=2, ge=1, le=20)
    layer3_vector_max_overflow: int = Field(default=2, ge=0, le=20)
    layer3_vector_page_limit: int = Field(default=500, ge=100, le=500)
    layer3_vector_writer_role: str | None = Field(default=None, pattern=r"^[a-z_][a-z0-9_]{2,62}$")
    layer3_vector_reader_role: str | None = Field(default=None, pattern=r"^[a-z_][a-z0-9_]{2,62}$")
    layer3_vector_hnsw_parity_gate_passed: bool = False
    layer3_vector_hnsw_ef_search: int = Field(default=100, ge=10, le=1000)
    # L3-M03 Knowledge Graph. Credentials remain file-backed and the capability is off by default.
    enable_layer3_graph_runtime: bool = False
    layer3_graph_uri: str | None = None
    layer3_graph_database: str = Field(default="neo4j", pattern=r"^[A-Za-z][A-Za-z0-9._-]{0,62}$")
    layer3_graph_username: str | None = Field(default=None, min_length=1, max_length=128)
    layer3_graph_password_file: Path | None = None
    layer3_graph_connection_timeout_seconds: float = Field(default=10.0, ge=1.0, le=60.0)
    layer3_graph_transaction_timeout_seconds: float = Field(default=30.0, ge=1.0, le=120.0)
    layer3_graph_max_retry_seconds: float = Field(default=15.0, ge=0.0, le=60.0)
    layer3_graph_max_connection_pool_size: int = Field(default=10, ge=1, le=100)
    # L4-M01 Unified Access. Business ingress is fail-closed until explicit wiring and gates pass.
    enable_layer4_unified_access_runtime: bool = False
    layer4_unified_access_cursor_key_file: Path | None = None
    layer4_unified_access_request_max_bytes: int = Field(default=65_536, ge=1024, le=65_536)
    layer4_unified_access_response_max_bytes: int = Field(default=1_048_576, ge=1024, le=1_048_576)
    # Measured: entity questions 3-8 s, text 3-5 s (warm encoder), graph ~6 s.
    layer4_unified_access_deadline_seconds: float = Field(default=30.0, ge=1.0, le=30.0)
    layer4_unified_access_roles: tuple[str, ...] = ()
    #: Organization of REST principals (the data tenant, e.g. ``thesis-org``); default tenant_id.
    layer4_unified_access_organization_id: str | None = Field(
        default=None, min_length=1, max_length=64
    )
    layer4_unified_access_scopes: tuple[str, ...] = ()
    # L4-M08 owner-authored policy file (versioned with the code; see src/config/layer4).
    layer4_access_policy_file: Path = Path("src/config/layer4/access-policy.json")
    # Append-only journal of the safe Layer 4 audit projection (survives restarts; None: log only).
    layer4_audit_journal_file: Path | None = Path(".runtime/audit/layer4-knowledge-access.jsonl")
    # L2-M06 document-reading model (optional; without a key M06 runs RULE_ONLY).
    m06_model_provider: Literal["none", "gemini"] = "none"
    m06_model_name: str = Field(default="gemini-3.1-flash-lite", pattern=r"^[A-Za-z0-9._-]{3,80}$")
    m06_model_endpoint: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta", pattern=r"^https://"
    )
    m06_model_api_key_file: Path | None = None
    m06_model_thinking_level: Literal["NONE", "MINIMAL", "LOW", "MEDIUM", "HIGH"] = "LOW"
    m06_model_requests_per_minute: int = Field(default=5, ge=1, le=1000)
    m06_model_daily_request_limit: int = Field(default=200, ge=1, le=100_000)
    m06_model_max_calls_per_step: int = Field(default=20, ge=1, le=1000)
    m06_model_timeout_seconds: float = Field(default=60.0, gt=0, le=120)
    # L2-M07 profile B (dense).  "bge-m3" composes the pinned local model when its files are
    # present under m07_model_root (default: <layer2_content_root>/../models); otherwise M07
    # keeps running with the LEXICAL profile only.
    m07_dense_profile: Literal["none", "bge-m3"] = "bge-m3"
    m07_model_root: Path | None = None
    management_roles: frozenset[
        Literal["REVIEWER", "OPERATOR", "DATA_STEWARD", "SECURITY_ADMIN"]
    ] = frozenset({"REVIEWER", "OPERATOR"})
    # /api/management/v1 identity. "development_headers" trusts X-Principal-ID / X-Roles /
    # X-Organization-ID from the client (safe only on 127.0.0.1). "local_token" requires the
    # local bearer token (dev_token_file) and makes the identity server-owned: the principal is
    # replaced and X-Roles may only narrow ``management_v1_roles`` (an admin role grants all).
    # "accounts": internal accounts sign in (no registration); the session token owns the
    # identity and the administrator's per-role feature matrix guards the commands.
    management_identity_mode: Literal["development_headers", "local_token", "accounts"] = (
        "development_headers"
    )
    management_access_file: Path = Path(".runtime/management/access-control.json")
    management_session_secret_file: Path = Path(".runtime/management/session.key")
    management_session_ttl_minutes: int = Field(default=480, ge=5, le=7 * 24 * 60)
    management_v1_principal_id: str = Field(
        default="local-operator", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:@-]+$"
    )
    management_v1_roles: tuple[str, ...] = ("PLATFORM_ADMIN",)
    management_v1_organization_ids: tuple[str, ...] = ()

    @property
    def google_drive_runtime_enabled(self) -> bool:
        """Enable Drive automatically only for interactive local profiles."""
        if self.enable_google_drive_runtime is not None:
            return self.enable_google_drive_runtime
        return self.profile in {"development", "test"}

    @field_validator("layer2_artifact_store_endpoint")
    @classmethod
    def validate_artifact_endpoint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Layer 2 artifact endpoint must be an HTTP(S) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Layer 2 artifact endpoint must not contain credentials or query data")
        return value.rstrip("/")

    @field_validator("layer3_graph_uri")
    @classmethod
    def validate_graph_uri(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"neo4j", "neo4j+s", "bolt", "bolt+s"} or not parsed.hostname:
            raise ValueError("Layer 3 graph URI must be a Neo4j/Bolt URI")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Layer 3 graph URI must not contain credentials or query data")
        return value.rstrip("/")

    @field_validator("environment_id", "tenant_id")
    @classmethod
    def validate_scoped_identifier(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not _IDENTIFIER_PATTERN.fullmatch(normalized):
            raise ValueError("must contain 3-64 lowercase letters, digits, or hyphens")
        return normalized

    @field_validator("bind_host")
    @classmethod
    def validate_bind_host(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"127.0.0.1", "0.0.0.0"}:  # noqa: S104  # nosec B104  # allowlist literal, container-internal bind only
            raise ValueError("bind_host must be localhost or container-internal")
        return normalized

    @field_validator("broker_url")
    @classmethod
    def validate_broker_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
            raise ValueError("broker_url must be a Redis URL")
        if parsed.username or parsed.password:
            raise ValueError("broker_url must not contain inline credentials")
        return value

    @field_validator("broker_host")
    @classmethod
    def normalize_broker_host(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower().rstrip(".")
        if not normalized or any(character.isspace() for character in normalized):
            raise ValueError("broker host is invalid")
        return normalized

    @field_validator("broker_user")
    @classmethod
    def normalize_broker_user(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized or any(character.isspace() for character in normalized):
            raise ValueError("broker user is invalid")
        return normalized

    @field_validator(
        "health_check_timeout_seconds",
        "health_overall_timeout_seconds",
        "publish_timeout_seconds",
        "smoke_deadline_seconds",
        "worker_soft_limit_seconds",
        "worker_hard_limit_seconds",
        "broker_visibility_timeout_seconds",
        "graceful_shutdown_seconds",
        "result_retention_hours",
        "layer2_recovery_interval_seconds",
        "layer2_outbox_interval_seconds",
    )
    @classmethod
    def validate_finite_positive_budget(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("budget must be finite and greater than zero")
        return value

    @model_validator(mode="after")
    def validate_invariants(self) -> Self:
        if self.health_check_timeout_seconds > self.health_overall_timeout_seconds:
            raise ValueError("health check timeout must not exceed overall timeout")
        if not (
            self.worker_soft_limit_seconds < self.worker_hard_limit_seconds
            and self.worker_hard_limit_seconds < self.broker_visibility_timeout_seconds
            and self.worker_hard_limit_seconds < self.smoke_deadline_seconds
        ):
            raise ValueError(
                "worker soft < hard < broker visibility and smoke deadline is required"
            )
        if self.result_retention_hours < 24:
            raise ValueError("result retention must be at least 24 hours")
        if self.enable_google_drive_runtime is True and self.profile not in {
            "development",
            "test",
        }:
            raise ValueError("Google Drive runtime may be enabled only in development or test")
        if (
            self.enable_layer2_runtime
            and self.profile in {"development", "test", "checkpoint"}
            and self.layer2_content_root is None
        ):
            raise ValueError("layer2_content_root is required for local/checkpoint Layer 2")
        if self.profile == "production_like":
            required = {
                "artifact endpoint": self.layer2_artifact_store_endpoint,
                "artifact bucket": self.layer2_artifact_store_bucket,
                "artifact region": self.layer2_artifact_store_region,
                "artifact access key id": self.layer2_artifact_store_access_key_id,
                "artifact secret key file": self.layer2_artifact_store_secret_key_file,
                "encryption master key file": self.layer2_encryption_master_key_file,
                "encryption key version": self.layer2_encryption_key_version,
            }
            missing = [name for name, value in required.items() if value is None]
            if missing:
                raise ValueError(f"production-like Layer 2 is missing: {', '.join(missing)}")
            if self.layer2_content_root is not None:
                raise ValueError("local Layer 2 content root is forbidden in production-like")
            gates = {
                "Layer 2 runtime": self.enable_layer2_runtime,
                "durable outbox": self.enable_layer2_durable_outbox,
                "production M05 index": self.enable_layer2_production_index,
                "recovery worker": self.enable_layer2_recovery_worker,
                "observability": self.enable_layer2_observability,
            }
            disabled = [name for name, enabled in gates.items() if not enabled]
            if disabled:
                raise ValueError(f"production-like Layer 2 requires: {', '.join(disabled)}")
        if self.enable_layer3_graph_runtime and any(
            value is None
            for value in (
                self.layer3_graph_uri,
                self.layer3_graph_username,
                self.layer3_graph_password_file,
            )
        ):
            raise ValueError("enabled Layer 3 graph requires URI, username, and password file")
        if self.enable_layer3_catalog_runtime and self.layer3_catalog_cursor_secret_file is None:
            raise ValueError("enabled Layer 3 catalog requires a cursor secret file")
        if (
            self.enable_layer4_unified_access_runtime
            and self.layer4_unified_access_cursor_key_file is None
        ):
            raise ValueError("enabled L4-M01 requires a cursor key file")
        managed_broker = (
            self.broker_host,
            self.broker_port,
            self.broker_database,
            self.broker_user,
            self.broker_password_file,
            self.broker_tls,
        )
        if any(value is not None for value in managed_broker) and not all(
            value is not None for value in managed_broker
        ):
            raise ValueError("managed broker configuration must define every broker field")
        if not any(value is not None for value in managed_broker) and self.broker_url is None:
            raise ValueError("broker_url or complete managed broker configuration is required")
        self._validate_secret_paths()
        return self

    def _validate_secret_paths(self) -> None:
        root = self.secret_root.resolve()
        resolved: list[Path] = [
            self.operational_password_file.resolve(),
            self.dev_token_file.resolve(),
        ]
        if self.broker_password_file is not None:
            resolved.append(self.broker_password_file.resolve())
        for optional_secret in (
            self.layer2_artifact_store_secret_key_file,
            self.layer2_encryption_master_key_file,
            self.layer3_graph_password_file,
            self.layer3_catalog_cursor_secret_file,
            self.layer4_unified_access_cursor_key_file,
        ):
            if optional_secret is not None:
                resolved.append(optional_secret.resolve())
        if len(set(resolved)) != len(resolved):
            raise ValueError("each runtime secret must use a different file")
        for path in resolved:
            if not path.is_relative_to(root):
                raise ValueError("secret file must be located inside secret_root")
            if not path.is_file():
                raise ValueError("configured secret file does not exist")
            if not path.read_text(encoding="utf-8").strip():
                raise ValueError("secret file must not be empty")

    @staticmethod
    def _read_secret(path: Path) -> SecretStr:
        value = path.read_text(encoding="utf-8").strip()
        if not value:
            raise ValueError("secret file must not be empty")
        return SecretStr(value)

    def operational_password(self) -> SecretStr:
        return self._read_secret(self.operational_password_file)

    def development_token(self) -> SecretStr:
        return self._read_secret(self.dev_token_file)

    def layer2_artifact_secret_key(self) -> SecretStr:
        if self.layer2_artifact_store_secret_key_file is None:
            raise ValueError("Layer 2 artifact secret key is not configured")
        return self._read_secret(self.layer2_artifact_store_secret_key_file)

    def layer2_encryption_master_key(self) -> SecretStr:
        if self.layer2_encryption_master_key_file is None:
            raise ValueError("Layer 2 encryption master key is not configured")
        return self._read_secret(self.layer2_encryption_master_key_file)

    def layer3_graph_password(self) -> SecretStr:
        if self.layer3_graph_password_file is None:
            raise ValueError("Layer 3 graph password is not configured")
        return self._read_secret(self.layer3_graph_password_file)

    def m06_model_status(self) -> Literal["DISABLED", "KEY_MISSING", "CONFIGURED"]:
        """Whether M06 can use its model; never fails startup over an optional key."""
        if self.m06_model_provider == "none":
            return "DISABLED"
        return "CONFIGURED" if self.m06_model_api_key() is not None else "KEY_MISSING"

    def m06_model_api_key(self) -> SecretStr | None:
        if self.m06_model_provider == "none" or self.m06_model_api_key_file is None:
            return None
        path = self.m06_model_api_key_file.resolve()
        if not path.is_relative_to(self.secret_root.resolve()) or not path.is_file():
            return None
        value = _decode_key_file(path.read_bytes())
        return SecretStr(value) if value else None

    def broker_connection_url(self) -> SecretStr:
        """Resolve one runtime broker URL without exposing managed credentials in settings."""
        if self.broker_host is None:
            if self.broker_url is None:  # pragma: no cover - guarded by model validation
                raise ValueError("broker configuration is incomplete")
            return SecretStr(self.broker_url)
        if (
            self.broker_port is None
            or self.broker_database is None
            or self.broker_user is None
            or self.broker_password_file is None
            or self.broker_tls is None
        ):  # pragma: no cover - guarded by model validation
            raise ValueError("managed broker configuration is incomplete")
        password = self._read_secret(self.broker_password_file).get_secret_value()
        scheme = "rediss" if self.broker_tls else "redis"
        user = quote(self.broker_user, safe="")
        encoded_password = quote(password, safe="")
        return SecretStr(
            f"{scheme}://{user}:{encoded_password}@{self.broker_host}:"
            f"{self.broker_port}/{self.broker_database}"
        )

    def operational_database_url(self) -> URL:
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.operational_user,
            password=self.operational_password().get_secret_value(),
            host=self.operational_identity.host,
            port=self.operational_identity.port,
            database=self.operational_identity.database,
        )

    def curated_database_url(self) -> URL:
        """M01 uses the managed file-backed database credential without exposing it."""
        return self.operational_database_url()

    def vector_database_url(self) -> URL:
        """M02 uses the managed database credential; roles are selected per transaction."""
        return self.operational_database_url()

    def catalog_database_url(self) -> URL:
        """M04 uses the managed database credential with its own schema and writer role."""
        return self.operational_database_url()

    def layer3_catalog_cursor_secret(self) -> SecretStr:
        if self.layer3_catalog_cursor_secret_file is None:
            raise ValueError("Layer 3 catalog cursor secret is not configured")
        return self._read_secret(self.layer3_catalog_cursor_secret_file)
