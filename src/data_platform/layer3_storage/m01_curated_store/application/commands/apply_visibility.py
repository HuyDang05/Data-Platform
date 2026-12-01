"""Apply completed-receipt visibility commands with monotonic CAS."""

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Literal, cast

from data_platform.layer3_storage.m01_curated_store.domain.membership import (
    activate_projection,
    revoke_memberships,
)
from data_platform.layer3_storage.m01_curated_store.ports import VisibilityRepository
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedVisibilityCommandV1,
    CuratedVisibilityResultV1,
)
from data_platform.layer3_storage.m01_curated_store.public.v1.visibility import (
    CuratedVisibilityErrorV1,
)


class ApplyVisibility:
    def __init__(
        self, repository: VisibilityRepository, *, now: Callable[[], datetime] | None = None
    ) -> None:
        self._repository = repository
        self._now = now or (lambda: datetime.now(UTC))

    def execute(self, command: CuratedVisibilityCommandV1) -> CuratedVisibilityResultV1:
        current = self._repository.get_projection(command.organization_id, command.scope_key)
        if self._repository.get_command_result(command.command_id, command.command_checksum):
            version = current.projection_version if current else 0
            return self._result(command, "UNCHANGED", version, 0)
        manifest = self._repository.get_manifest(
            command.organization_id, command.manifest_id, command.manifest_version
        )
        if manifest is None or manifest.manifest_checksum != command.manifest_checksum:
            return self._failed(command, current, "L3-M01-MANIFEST-NOT-VERIFIED")
        if not self._repository.is_manifest_verified(
            command.organization_id, command.manifest_id, command.manifest_version
        ):
            return self._failed(command, current, "L3-M01-MANIFEST-NOT-VERIFIED")
        memberships = self._repository.list_memberships(command.organization_id, command.scope_key)
        try:
            if command.action == "ACTIVATE_HEAD":
                actual_previous = current.manifest_version if current else None
                if command.expected_previous_manifest_version != actual_previous:
                    return self._failed(command, current, "L3-M01-VISIBILITY-CONFLICT")
                projection, changed = activate_projection(
                    current,
                    manifest,
                    memberships,
                    receipt_id=command.receipt_id,
                    receipt_checksum=command.receipt_checksum,
                    expected_projection_version=command.expected_projection_version,
                    correlation_id=command.correlation_id,
                    now=self._now(),
                )
            else:
                if current is None or current.manifest_id != command.manifest_id:
                    return self._failed(command, current, "L3-M01-VISIBILITY-CONFLICT")
                projection, changed = revoke_memberships(
                    current,
                    memberships,
                    expected_projection_version=command.expected_projection_version,
                    now=self._now(),
                )
            changed_count = sum(
                before.state != after.state
                for before, after in zip(memberships, changed, strict=True)
            )
            self._repository.apply_projection(
                projection,
                changed,
                command_id=command.command_id,
                command_checksum=command.command_checksum,
            )
            return self._result(command, "APPLIED", projection.projection_version, changed_count)
        except Exception as error:
            code = getattr(error, "code", "L3-M01-RETRYABLE-STORE")
            allowed = {
                "L3-M01-VISIBILITY-CONFLICT",
                "L3-M01-HEAD-REGRESSION",
                "L3-M01-MANIFEST-NOT-VERIFIED",
                "L3-M01-RECEIPT-MISMATCH",
                "L3-M01-TENANT-MISMATCH",
                "L3-M01-RETRYABLE-STORE",
            }
            return self._failed(
                command, current, code if code in allowed else "L3-M01-RETRYABLE-STORE"
            )

    def _result(
        self,
        command: CuratedVisibilityCommandV1,
        status: Literal["APPLIED", "UNCHANGED", "FAILED"],
        projection_version: int,
        changed: int,
        error: CuratedVisibilityErrorV1 | None = None,
    ) -> CuratedVisibilityResultV1:
        return CuratedVisibilityResultV1(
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

    def _failed(
        self, command: CuratedVisibilityCommandV1, current: object, code: str
    ) -> CuratedVisibilityResultV1:
        version = getattr(current, "projection_version", 0)
        error = CuratedVisibilityErrorV1(
            code=cast(
                Literal[
                    "L3-M01-VISIBILITY-CONFLICT",
                    "L3-M01-HEAD-REGRESSION",
                    "L3-M01-MANIFEST-NOT-VERIFIED",
                    "L3-M01-RECEIPT-MISMATCH",
                    "L3-M01-TENANT-MISMATCH",
                    "L3-M01-RETRYABLE-STORE",
                ],
                code,
            ),
            retryable=code == "L3-M01-RETRYABLE-STORE",
            safe_message="visibility command rejected",
        )
        return self._result(command, "FAILED", version, 0, error)


__all__ = ["ApplyVisibility"]
