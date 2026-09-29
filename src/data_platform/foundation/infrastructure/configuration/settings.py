"""Strict environment configuration loaded before any side effect."""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

_IDENTIFIER_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]{2,63}$")
_DATABASE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


class DatabaseIdentity(BaseModel):
    """Credential-free canonical identity of one PostgreSQL database."""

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


def require_distinct_database_targets(operational: DatabaseIdentity, crm: DatabaseIdentity) -> None:
    """Reject two labels that normalize to the same credential-free database target."""
    if operational.canonical == crm.canonical:
        raise ValueError("operational and CRM must not share one canonical target")


class EnvironmentConfiguration(BaseSettings):
    """Validated F000 runtime settings with secret values read only from files."""

    model_config = SettingsConfigDict(
        env_prefix="DATA_PLATFORM_",
        env_nested_delimiter="__",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="forbid",
        frozen=True,
    )

    profile: Literal["development", "test", "ci"]
    environment_id: str
    tenant_id: str
    compose_project: str
    bind_host: str
    api_port: int = Field(ge=1, le=65535)

    operational_identity: DatabaseIdentity
    crm_identity: DatabaseIdentity
    operational_user: str = Field(min_length=1, max_length=63)
    crm_user: str = Field(min_length=1, max_length=63)
    secret_root: Path
    operational_password_file: Path
    crm_password_file: Path | None = None
    layer2_source_password_file: Path | None = None
    dev_token_file: Path
    pdf_readonly_access_key_file: Path | None = None
    pdf_readonly_secret_key_file: Path | None = None
    pdf_readonly_credential_ref: str = "local://pdf-demo-readonly"
    broker_url: str

    health_check_timeout_seconds: float = 2.0
    health_overall_timeout_seconds: float = 5.0
    publish_timeout_seconds: float = 5.0
    smoke_deadline_seconds: float = 60.0
    worker_soft_limit_seconds: float = 5.0
    worker_hard_limit_seconds: float = 10.0
    broker_visibility_timeout_seconds: float = 30.0
    graceful_shutdown_seconds: float = 30.0
    max_execution_attempts: int = Field(default=3, ge=1, le=5)
    result_retention_hours: float = 24.0

    @field_validator("environment_id", "tenant_id", "compose_project")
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
        if normalized not in {"127.0.0.1", "0.0.0.0"}:  # noqa: S104 - container bind is explicit
            raise ValueError("bind_host must be localhost or container-internal")
        return normalized

    @field_validator("broker_url")
    @classmethod
    def validate_broker_url(cls, value: str) -> str:
        parsed = urlsplit(value)
        if parsed.scheme not in {"redis", "rediss"} or not parsed.hostname:
            raise ValueError("broker_url must be a Redis URL")
        if parsed.username or parsed.password:
            raise ValueError("broker_url must not contain inline credentials")
        return value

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
    )
    @classmethod
    def validate_finite_positive_budget(cls, value: float) -> float:
        if not math.isfinite(value) or value <= 0:
            raise ValueError("budget must be finite and greater than zero")
        return value

    @model_validator(mode="after")
    def validate_invariants(self) -> Self:
        self.require_database_separation()
        if self.health_check_timeout_seconds > self.health_overall_timeout_seconds:
            raise ValueError("health check timeout must not exceed overall timeout")
        if not (
            self.worker_soft_limit_seconds
            < self.worker_hard_limit_seconds
            < self.broker_visibility_timeout_seconds
            < self.smoke_deadline_seconds
        ):
            raise ValueError("worker soft < hard < broker visibility < smoke deadline is required")
        if self.result_retention_hours < 24:
            raise ValueError("result retention must be at least 24 hours")
        if (self.pdf_readonly_access_key_file is None) != (
            self.pdf_readonly_secret_key_file is None
        ):
            raise ValueError("PDF readonly credential files must be configured together")
        self._validate_secret_paths()
        return self

    def require_database_separation(self) -> None:
        """Recheck the invariant at every side-effect boundary."""
        require_distinct_database_targets(self.operational_identity, self.crm_identity)

    def _validate_secret_paths(self) -> None:
        root = self.secret_root.resolve()
        paths = tuple(
            path
            for path in (
                self.operational_password_file,
                self.crm_password_file,
                self.layer2_source_password_file,
                self.dev_token_file,
                self.pdf_readonly_access_key_file,
                self.pdf_readonly_secret_key_file,
            )
            if path is not None
        )
        resolved = [path.resolve() for path in paths]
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

    def crm_password(self) -> SecretStr:
        if self.crm_password_file is None:
            raise ValueError("CRM credential is not granted to this process")
        return self._read_secret(self.crm_password_file)

    def layer2_source_password(self) -> SecretStr:
        if self.layer2_source_password_file is None:
            raise ValueError("Layer 2 source credential is not granted to this process")
        return self._read_secret(self.layer2_source_password_file)

    def development_token(self) -> SecretStr:
        return self._read_secret(self.dev_token_file)

    def pdf_readonly_access_key(self) -> SecretStr:
        if self.pdf_readonly_access_key_file is None:
            raise ValueError("PDF readonly access key is not granted to this process")
        return self._read_secret(self.pdf_readonly_access_key_file)

    def pdf_readonly_secret_key(self) -> SecretStr:
        if self.pdf_readonly_secret_key_file is None:
            raise ValueError("PDF readonly secret key is not granted to this process")
        return self._read_secret(self.pdf_readonly_secret_key_file)

    def operational_database_url(self) -> URL:
        self.require_database_separation()
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.operational_user,
            password=self.operational_password().get_secret_value(),
            host=self.operational_identity.host,
            port=self.operational_identity.port,
            database=self.operational_identity.database,
        )
