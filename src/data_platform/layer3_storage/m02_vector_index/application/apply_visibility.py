"""Apply M04-commanded current-head activate/revoke with CAS (BR03/BR06).

M02 never issues a receipt, never selects ``latest`` and never infers currentness from its own
VERIFIED state: the command must carry an M04 COMPLETED receipt that the M04 port confirms.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from datetime import UTC, datetime
from typing import Literal, cast

from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    VISIBILITY_ERROR_CODES,
    ManifestNotVerified,
    ReceiptMismatch,
    TenantMismatch,
    VisibilityConflict,
    safe_code,
)
from data_platform.layer3_storage.m02_vector_index.domain.membership import (
    activate_head,
    revoke_head,
)
from data_platform.layer3_storage.m02_vector_index.ports import (
    AuditEvent,
    AuditSink,
    CompletedReceiptPort,
    VisibilityRepository,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    VectorVisibilityCommandV1,
    VectorVisibilityErrorV1,
    VectorVisibilityResultV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.visibility import VisibilityErrorCode


class ApplyVectorVisibility:
    def __init__(
        self,
        repository: VisibilityRepository,
        receipts: CompletedReceiptPort,
        audit: AuditSink,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._receipts = receipts
        self._audit = audit
        self._now = now or (lambda: datetime.now(UTC))

    def _verify_receipt(self, command: VectorVisibilityCommandV1) -> None:
        receipt = self._receipts.get(command.organization_id, command.receipt_id)
        if receipt is None:
            raise ReceiptMismatch()
        if receipt.organization_id != command.organization_id:
            raise TenantMismatch()
        if (
            receipt.state,
            receipt.receipt_checksum,
            receipt.manifest_id,
            receipt.manifest_version,
            receipt.manifest_checksum,
        ) != (
            "COMPLETED",
            command.receipt_checksum,
            command.manifest_id,
            command.manifest_version,
            command.manifest_checksum,
        ):
            raise ReceiptMismatch()

    def execute(self, command: VectorVisibilityCommandV1) -> VectorVisibilityResultV1:
        current = None
        try:
            current = self._repository.get_projection(command.organization_id, command.scope_key)
            prior = self._repository.get_command(command.command_id)
            if prior is not None:
                checksum, version = prior
                if checksum != command.command_checksum:
                    raise VisibilityConflict("command id reused with another checksum")
                return self._result(command, "UNCHANGED", version, 0)
            manifest = self._repository.get_manifest(
                command.organization_id, command.manifest_id, command.manifest_version
            )
            if manifest is None or manifest.manifest_checksum != command.manifest_checksum:
                raise ManifestNotVerified()
            if manifest.scope_key != command.scope_key:
                raise VisibilityConflict("manifest is bound to another scope")
            states = self._repository.manifest_artifact_states(
                command.organization_id, command.manifest_id, command.manifest_version
            )
            if command.action == "ACTIVATE_HEAD" and (
                not states or any(state != "VERIFIED" for state in states)
            ):
                raise ManifestNotVerified()
            self._verify_receipt(command)
            memberships = self._repository.list_memberships(
                command.organization_id, command.scope_key
            )
            now = self._now()
            if command.action == "ACTIVATE_HEAD":
                projection, changed = activate_head(
                    current,
                    manifest,
                    memberships,
                    receipt_id=command.receipt_id,
                    receipt_checksum=command.receipt_checksum,
                    expected_previous_manifest_version=command.expected_previous_manifest_version,
                    expected_projection_version=command.expected_projection_version,
                    correlation_id=command.correlation_id,
                    now=now,
                )
            else:
                if current is None or (current.manifest_id, current.manifest_version) != (
                    command.manifest_id,
                    command.manifest_version,
                ):
                    raise VisibilityConflict("only the current head can be revoked")
                projection, changed = revoke_head(
                    current,
                    memberships,
                    expected_projection_version=command.expected_projection_version,
                    now=now,
                )
            changed_count = sum(
                before.state != after.state
                for before, after in zip(memberships, changed, strict=True)
            )
            self._repository.apply_projection(
                projection,
                tuple(
                    after
                    for before, after in zip(memberships, changed, strict=True)
                    if before != after
                ),
                expected_projection_version=command.expected_projection_version,
                command_id=command.command_id,
                command_checksum=command.command_checksum,
            )
            self._append_audit(command, "APPLIED", changed_count)
            return self._result(command, "APPLIED", projection.projection_version, changed_count)
        except Exception as error:
            code = safe_code(error, VISIBILITY_ERROR_CODES)
            self._append_audit(command, code, 0)
            version = current.projection_version if current is not None else 0
            return self._result(
                command,
                "FAILED",
                version,
                0,
                VectorVisibilityErrorV1(
                    code=cast(VisibilityErrorCode, code),
                    retryable=code == "L3-M02-RETRYABLE-STORE",
                    safe_message="visibility command rejected",
                ),
            )

    def _result(
        self,
        command: VectorVisibilityCommandV1,
        status: Literal["APPLIED", "UNCHANGED", "FAILED"],
        projection_version: int,
        changed: int,
        error: VectorVisibilityErrorV1 | None = None,
    ) -> VectorVisibilityResultV1:
        return VectorVisibilityResultV1(
            command_id=command.command_id,
            organization_id=command.organization_id,
            correlation_id=command.correlation_id,
            scope_key=command.scope_key,
            manifest_id=command.manifest_id,
            manifest_version=command.manifest_version,
            status=status,
            projection_version=projection_version,
            changed_membership_count=changed,
            error=error,
            applied_at=self._now(),
        )

    def _append_audit(self, command: VectorVisibilityCommandV1, outcome: str, changed: int) -> None:
        with suppress(Exception):  # audit failure never changes the command outcome
            self._audit.append(
                AuditEvent(
                    "VECTOR_VISIBILITY",
                    command.organization_id,
                    command.correlation_id,
                    outcome,
                    self._now(),
                    (
                        ("action", command.action),
                        ("scope_key", command.scope_key),
                        ("manifest_id", command.manifest_id),
                    ),
                    (("changed_memberships", changed),),
                )
            )


__all__ = ["ApplyVectorVisibility"]
