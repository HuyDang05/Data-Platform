"""Sanitized append-only audit policy for foundation operations."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from data_platform.foundation.application.ports.audit import AuditAppender
from data_platform.shared.kernel.build import ApplicationBuild
from data_platform.shared.kernel.clock import Clock

AuditResult = Literal["allowed", "denied", "failed"]
_AUDIT_NAME = re.compile(r"^[a-z][a-z0-9._-]{1,63}$")


@dataclass(frozen=True, slots=True)
class AuditCommand:
    """Value-only security fact; request bodies and credentials have no field here."""

    actor_id: str
    action: str
    target_type: str
    environment_id: str
    tenant_id: str | None
    correlation_id: UUID
    result: AuditResult
    target_id: UUID | None = None
    error_code: str | None = None


class RecordAudit:
    """Validate and append one immutable, secret-free audit fact."""

    def __init__(
        self,
        appender: AuditAppender,
        clock: Clock,
        build: ApplicationBuild,
        *,
        id_factory: Callable[[], UUID] = uuid4,
    ) -> None:
        self._appender = appender
        self._clock = clock
        self._build = build
        self._id_factory = id_factory

    def execute(self, command: AuditCommand) -> None:
        for field, value in (
            ("actor_id", command.actor_id),
            ("action", command.action),
            ("target_type", command.target_type),
            ("environment_id", command.environment_id),
        ):
            if not _AUDIT_NAME.fullmatch(value):
                raise ValueError(f"invalid audit {field}")
        if command.tenant_id is not None and not _AUDIT_NAME.fullmatch(command.tenant_id):
            raise ValueError("invalid audit tenant_id")
        if command.error_code is not None and not re.fullmatch(
            r"[A-Z][A-Z0-9_]{1,63}", command.error_code
        ):
            raise ValueError("invalid audit error_code")
        self._appender.append(
            {
                "id": self._id_factory(),
                "schema_version": "1.0",
                "actor_id": command.actor_id,
                "action": command.action,
                "target_type": command.target_type,
                "target_id": command.target_id,
                "environment_id": command.environment_id,
                "tenant_id": command.tenant_id,
                "correlation_id": command.correlation_id,
                "result": command.result,
                "error_code": command.error_code,
                "occurred_at": self._clock.now(),
                "build_version": self._build.application_version,
            }
        )
