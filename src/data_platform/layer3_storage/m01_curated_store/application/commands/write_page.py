"""Validate and atomically commit one bounded curated page."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import Literal, cast

from data_platform.layer3_storage.m01_curated_store.domain.artifacts import CuratedArtifactVersion
from data_platform.layer3_storage.m01_curated_store.domain.integrity import (
    PageIdentity,
    PageReceipt,
    canonical_root,
    owner_checksum_binding,
    resolve_replay,
)
from data_platform.layer3_storage.m01_curated_store.ports import (
    AuditAppender,
    AuditEvent,
    CuratedWriteRepository,
    ReferenceValidationPort,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedWriteRequestV1,
    CuratedWriteResultV1,
)
from data_platform.layer3_storage.m01_curated_store.public.v1.write import CuratedWriteErrorV1


class WriteCuratedPage:
    def __init__(
        self,
        repository: CuratedWriteRepository,
        references: ReferenceValidationPort,
        audit: AuditAppender,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository = repository
        self._references = references
        self._audit = audit
        self._now = now or (lambda: datetime.now(UTC))

    @staticmethod
    def _reference_ids(request: CuratedWriteRequestV1) -> tuple[str, ...]:
        values: set[str] = set()
        for item in request.items:
            values.update(item.evidence_reference_ids)
            values.update(item.source_reference_ids)
            values.add(item.classification.binding_ref)
            fields = getattr(item, "fields", {})
            for field in fields.values():
                values.update(field.evidence_reference_ids)
                values.add(field.classification.binding_ref)
        return tuple(sorted(values))

    def _result(
        self,
        request: CuratedWriteRequestV1,
        *,
        status: Literal["COMMITTED", "UNCHANGED", "FAILED"],
        item_root: str,
        inserted: int = 0,
        unchanged: int = 0,
        rejected: int = 0,
        error: CuratedWriteErrorV1 | None = None,
        committed_at: datetime | None = None,
    ) -> CuratedWriteResultV1:
        return CuratedWriteResultV1(
            organization_id=request.organization_id,
            correlation_id=request.correlation_id,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            artifact_id=request.artifact_id,
            artifact_version=request.artifact_version,
            page_key=request.page_key,
            status=status,
            accepted_count=inserted + unchanged,
            inserted_count=inserted,
            unchanged_count=unchanged,
            rejected_count=rejected,
            item_root=item_root,
            page_checksum=request.page_checksum,
            committed_at=committed_at or self._now(),
            error=error,
        )

    def execute(self, request: CuratedWriteRequestV1) -> CuratedWriteResultV1:
        item_root = canonical_root([item.model_dump(mode="json") for item in request.items])
        identity = PageIdentity(
            request.organization_id,
            request.manifest_id,
            request.manifest_version,
            request.group_kind,
            request.artifact_id,
            request.artifact_version,
            request.page_key,
        )
        committed_at = self._now()
        receipt = PageReceipt(
            identity,
            request.page_checksum,
            len(request.items),
            item_root,
            len(request.items),
            0,
            request.reference_validation_receipt.receipt_id,
            request.reference_validation_receipt.receipt_checksum,
            sha256(request.idempotency_key.encode()).hexdigest(),
            committed_at,
            request.correlation_id,
        )
        try:
            prior = resolve_replay(self._repository.get_page(identity), receipt)
            if prior is not None:
                result = self._result(
                    request,
                    status="UNCHANGED",
                    item_root=prior.item_root,
                    unchanged=prior.item_count,
                    committed_at=prior.committed_at,
                )
                self._append_audit(request, "UNCHANGED", 0, prior.item_count)
                return result

            reference_ids = self._reference_ids(request)
            validation = self._references.validate(
                organization_id=request.organization_id,
                receipt_id=request.reference_validation_receipt.receipt_id,
                receipt_checksum=request.reference_validation_receipt.receipt_checksum,
                reference_set_root=request.reference_validation_receipt.reference_set_root,
                reference_ids=reference_ids,
            )
            if not validation.valid or set(validation.resolved_reference_ids) != set(reference_ids):
                return self._failed(request, item_root, "L3-M01-REFERENCE-GAP")

            artifact = self._repository.get_artifact(
                request.organization_id, request.artifact_id, request.artifact_version
            )
            known = artifact is not None
            if artifact is None:
                artifact = CuratedArtifactVersion(
                    request.organization_id,
                    request.artifact_id,
                    request.artifact_version,
                    request.artifact_checksum,
                    request.group_kind,
                    request.producer_module,
                    request.expected_item_count,
                    item_root,
                )
            else:
                owner_checksum_binding(artifact.artifact_checksum, request.artifact_checksum)
            committed = self._repository.commit_page(
                artifact,
                receipt,
                request,
                artifact_exists=known,
                # Recorded inside the page transaction, so the audit row commits with it.
                before_commit=lambda counts: self._append_audit(
                    request, "COMMITTED", counts.inserted_count, counts.unchanged_count
                ),
            )
            return self._result(
                request,
                status="COMMITTED",
                item_root=item_root,
                inserted=committed.inserted_count,
                unchanged=committed.unchanged_count,
                committed_at=committed_at,
            )
        except Exception as error:
            code = getattr(error, "code", "L3-M01-RETRYABLE-STORE")
            allowed = {
                "L3-M01-INTEGRITY-CONFLICT",
                "L3-M01-TENANT-MISMATCH",
                "L3-M01-REFERENCE-GAP",
                "L3-M01-CLASSIFICATION-GAP",
                "L3-M01-SCHEMA-CONFLICT",
                "L3-M01-RETRYABLE-STORE",
            }
            safe_code = code if code in allowed else "L3-M01-RETRYABLE-STORE"
            return self._failed(request, item_root, safe_code)

    def _failed(
        self, request: CuratedWriteRequestV1, item_root: str, code: str
    ) -> CuratedWriteResultV1:
        retryable = code == "L3-M01-RETRYABLE-STORE"
        error = CuratedWriteErrorV1(
            code=cast(
                Literal[
                    "L3-M01-INTEGRITY-CONFLICT",
                    "L3-M01-TENANT-MISMATCH",
                    "L3-M01-REFERENCE-GAP",
                    "L3-M01-CLASSIFICATION-GAP",
                    "L3-M01-SCHEMA-CONFLICT",
                    "L3-M01-RETRYABLE-STORE",
                ],
                code,
            ),
            retryable=retryable,
            safe_message="curated page rejected",
        )
        self._append_audit(request, code, 0, 0)
        return self._result(
            request, status="FAILED", item_root=item_root, rejected=len(request.items), error=error
        )

    def _append_audit(
        self, request: CuratedWriteRequestV1, outcome: str, inserted: int, unchanged: int
    ) -> None:
        self._audit.append(
            AuditEvent(
                "CURATED_PAGE_WRITE",
                request.organization_id,
                request.correlation_id,
                outcome,
                self._now(),
                (("manifest_id", request.manifest_id), ("artifact_id", request.artifact_id)),
                (("inserted", inserted), ("unchanged", unchanged)),
            )
        )


__all__ = ["WriteCuratedPage"]
