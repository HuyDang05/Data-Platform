"""Durable M08 final-publication orchestration around the V3 bridge."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
from uuid import UUID

from data_platform.layer2.contracts.v3 import (
    ArtifactReceiptV3,
    ExactRefV3,
    FinalPublicationCommitRequestV3,
    PublicationLifecycleCommandV3,
    publication_entries_root,
)
from data_platform.layer2.processing_workflow.public.v2.review import M08FinalCompletionV2
from data_platform.layer2.quality_review.application.commands.finalize_publication import finalize
from data_platform.layer2.quality_review.application.commands.prepare_publication import prepare
from data_platform.layer2.quality_review.domain.errors import PublicationIntegrityError
from data_platform.layer2.quality_review.domain.lifecycle import ManifestHead
from data_platform.layer2.quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2.quality_review.domain.partial import validate_partial
from data_platform.layer2.quality_review.domain.publication import (
    DesiredReceipt,
    DurableReceipt,
    PublicationIntent,
    verify_receipts,
)
from data_platform.layer2.quality_review.domain.retention import RetentionPin
from data_platform.layer2.quality_review.domain.revocation import Revocation
from data_platform.layer2.quality_review.ports.persistence import OutboxRecord, UnitOfWork
from data_platform.layer2.quality_review.ports.publication import Layer3PublicationV3
from data_platform.layer2.quality_review.public.v1.common import ExactRefV1
from data_platform.layer2.quality_review.public.v1.publication_readers import (
    PublishedManifestBindingV1,
)

UnitOfWorkFactory = Callable[[], UnitOfWork]


def _digest(*parts: object) -> str:
    return sha256("\0".join(str(part) for part in parts).encode()).hexdigest()


class DurablePublicationService:
    """Separate external durable commit from the local authoritative publish transaction."""

    def __init__(self, uow_factory: UnitOfWorkFactory, bridge: Layer3PublicationV3) -> None:
        self._uow_factory = uow_factory
        self._bridge = bridge

    @staticmethod
    def _entries(manifest: ArtifactManifest) -> tuple[DesiredReceipt, ...]:
        entries = tuple(
            entry
            for group in manifest.groups
            if group.applicable
            for entry in group.entries
        )
        if not entries:
            raise PublicationIntegrityError("final manifest has no accepted entries")
        identities = [(entry.artifact_id, entry.version) for entry in entries]
        if len(identities) != len(set(identities)):
            raise PublicationIntegrityError("final manifest has duplicate artifact identities")
        if any(entry.staging_catalog_id is None for entry in entries):
            raise PublicationIntegrityError("final manifest entry lacks durable staging binding")
        return tuple(
            DesiredReceipt(entry.artifact_id, entry.version, entry.checksum, entry.size_bytes)
            for entry in entries
        )

    @classmethod
    def _entries_root(cls, manifest: ArtifactManifest) -> str:
        return publication_entries_root(
            tuple(
                (item.artifact_id, item.version, item.checksum, item.size_bytes)
                for item in cls._entries(manifest)
            )
        )

    def prepare(self, manifest: ArtifactManifest) -> PublicationIntent:
        desired = self._entries(manifest)
        del desired
        completeness = validate_partial(
            manifest.groups,
            manifest.omissions,
            allow_partial=manifest.completeness == "PARTIAL",
        )
        if completeness != manifest.completeness:
            raise PublicationIntegrityError("manifest completeness binding mismatch")
        if (
            manifest.workflow_snapshot_id == "unbound"
            or manifest.input_root == "0" * 64
            or manifest.policy_root == "0" * 64
            or any(group.applicable and not group.applicability_proof for group in manifest.groups)
        ):
            raise PublicationIntegrityError(
                "manifest workflow/input/policy/applicability proof missing"
            )
        try:
            UUID(manifest.root_run_id)
        except ValueError as error:
            raise PublicationIntegrityError("manifest root run id is not canonical") from error
        with self._uow_factory() as uow:
            report = uow.quality_review.get_report(
                manifest.organization_id, manifest.quality_report_id
            )
            if (
                report is None
                or getattr(report, "decision", None) != "PASS"
                or getattr(report, "evaluation_state", None) != "COMPLETE"
                or getattr(report, "generation", None) != manifest.generation
                or getattr(getattr(report, "rule_results_ref", None), "count", 0) < 16
                or bool(getattr(report, "blocking_failures", ()))
                or bool(getattr(report, "unresolved_review_requirements", ()))
            ):
                raise PublicationIntegrityError("authoritative quality report is not PASS")
            committing, intent = prepare(manifest, uow.db_now() + timedelta(minutes=15))
            existing = uow.publication.get_intent(
                manifest.organization_id, intent.publication_key
            )
            if existing is not None:
                if (
                    existing.manifest_id != manifest.manifest_id
                    or existing.desired_checksum != manifest.content_checksum
                ):
                    raise PublicationIntegrityError("publication key identity conflict")
                return existing
            uow.publication.save_manifest(committing)
            uow.publication.save_intent(manifest.organization_id, intent)
            for group in manifest.groups:
                for entry in group.entries:
                    uow.publication.save_retention_pin(
                        manifest.organization_id,
                        RetentionPin(entry.artifact_id, "FINAL_MANIFEST_ENTRY"),
                    )
                    for reference_id in (
                        *entry.evidence_reference_ids,
                        *entry.source_reference_ids,
                    ):
                        uow.publication.save_retention_pin(
                            manifest.organization_id,
                            RetentionPin(reference_id, "EVIDENCE_OR_SOURCE_DEPENDENCY"),
                        )
            uow.publication.save_retention_pin(
                manifest.organization_id,
                RetentionPin(manifest.quality_report_id, "QUALITY_REPORT"),
            )
            uow.commit()
            return intent

    def _request(
        self, manifest: ArtifactManifest, intent: PublicationIntent, head: ManifestHead
    ) -> FinalPublicationCommitRequestV3:
        return FinalPublicationCommitRequestV3(
            organization_id=manifest.organization_id,
            publication_key=intent.publication_key,
            desired_manifest_ref=ExactRefV3(
                id=manifest.manifest_id,
                version=manifest.version,
                checksum=manifest.content_checksum,
            ),
            desired_manifest_checksum=manifest.content_checksum,
            entries_root=self._entries_root(manifest),
            entries_count=len(self._entries(manifest)),
            expected_head_ref=(
                None
                if head.manifest_id is None
                else ExactRefV3(id=head.manifest_id, version=1, checksum="0" * 64)
            ),
            expected_head_revision=head.revision,
            retention_dependencies_ref=ExactRefV3(
                id=f"{manifest.manifest_id}:retention",
                version=1,
                checksum=_digest(manifest.manifest_id, manifest.lineage_root, "retention"),
            ),
            authorized_caller_ref=ExactRefV3(
                id="L2-M08",
                version=1,
                checksum=_digest("L2-M08", manifest.organization_id, manifest.scope_key),
            ),
        )

    def publish(
        self,
        organization_id: str,
        publication_key: str,
        *,
        active_generation: int,
        cancelled: bool,
    ) -> ArtifactManifest:
        with self._uow_factory() as uow:
            intent = uow.publication.get_intent(organization_id, publication_key)
            if intent is None:
                raise KeyError(publication_key)
            manifest = uow.publication.get_manifest(organization_id, intent.manifest_id)
            if manifest is None:
                raise PublicationIntegrityError("publication intent has no manifest")
            if manifest.lifecycle == ManifestLifecycle.PUBLISHED:
                return manifest
            head = uow.publication.get_head(organization_id, manifest.scope_key) or ManifestHead(
                organization_id, manifest.scope_key, None
            )
            request = self._request(manifest, intent, head)

        batch = self._bridge.prepare_commit(request)
        if batch.commit_state != "COMPLETE":
            raise PublicationIntegrityError("durable publication receipt set is incomplete")
        receipts: list[ArtifactReceiptV3] = []
        cursor: str | None = None
        while True:
            page, cursor = self._bridge.read_receipts(
                organization_id, publication_key, cursor=cursor, limit=500
            )
            receipts.extend(page)
            if cursor is None:
                break
        actual = tuple(
            DurableReceipt(
                item.organization_id,
                item.publication_key,
                item.manifest_id,
                item.artifact_id,
                item.artifact_version,
                item.payload_checksum,
                item.size_bytes,
                item.storage_status,
            )
            for item in receipts
        )
        verify_receipts(
            organization_id,
            publication_key,
            manifest.manifest_id,
            self._entries(manifest),
            actual,
        )
        if (
            batch.receipt_set_count != len(actual)
            or batch.receipt_set_root != request.entries_root
            or batch.desired_entries_root != request.entries_root
        ):
            raise PublicationIntegrityError("batch receipt root/count mismatch")

        with self._uow_factory() as uow:
            current_intent = uow.publication.get_intent(organization_id, publication_key)
            current = uow.publication.get_manifest(organization_id, manifest.manifest_id)
            if current_intent is None or current is None:
                raise PublicationIntegrityError("publication authority disappeared")
            if current.lifecycle == ManifestLifecycle.PUBLISHED:
                return current
            current_head = uow.publication.get_head(organization_id, current.scope_key)
            head_before = current_head or ManifestHead(organization_id, current.scope_key, None)
            published, advanced = finalize(
                current,
                head_before,
                expected_head_revision=head_before.revision,
                active_generation=active_generation,
                cancelled=cancelled,
            )
            for receipt in actual:
                uow.publication.add_receipt(receipt)
            uow.publication.save_manifest(published)
            uow.publication.save_head(
                advanced,
                expected_revision=None if current_head is None else current_head.revision,
            )
            uow.publication.save_intent(
                organization_id, replace(current_intent, state="COMPLETE")
            )
            event_id = _digest("L2-M08-PUBLICATION-COMPLETE", publication_key)
            completion = M08FinalCompletionV2(
                run_id=UUID(published.root_run_id),
                generation=published.generation,
                manifest_ref=ExactRefV1(
                    id=published.manifest_id,
                    version=published.version,
                    checksum=published.content_checksum,
                ),
                manifest_checksum=published.content_checksum,
                publication_receipt_ref=ExactRefV1(
                    id=publication_key,
                    version=1,
                    checksum=request.entries_root,
                ),
                outcome=(
                    "PARTIAL" if published.completeness == "PARTIAL" else "SUCCEEDED"
                ),
            )
            uow.messaging.add_outbox(
                organization_id,
                OutboxRecord(
                    event_id=event_id,
                    aggregate_id=published.root_run_id,
                    event_type="layer2.publication.completed.v1",
                    payload_ref=f"manifest://{published.manifest_id}",
                    payload=completion.model_dump(mode="json"),
                ),
            )
            uow.commit()
            return published

    def reconcile(
        self,
        organization_id: str,
        publication_key: str,
        *,
        active_generation: int,
        cancelled: bool,
    ) -> ArtifactManifest:
        return self.publish(
            organization_id,
            publication_key,
            active_generation=active_generation,
            cancelled=cancelled,
        )

    def revoke(
        self,
        organization_id: str,
        manifest_id: str,
        *,
        expected_version: int,
        actor_role: str,
        reason_code: str,
        incident_ref: str,
        idempotency_key: str,
    ) -> ArtifactManifest:
        command = Revocation(
            manifest_id, expected_version, actor_role, reason_code, incident_ref
        )
        digest = _digest(manifest_id, expected_version, reason_code, incident_ref)
        with self._uow_factory() as uow:
            manifest = uow.publication.get_manifest(organization_id, manifest_id)
            if manifest is None:
                raise KeyError(manifest_id)
            if manifest.version != expected_version:
                raise PublicationIntegrityError("revoke manifest version conflict")
            accepted = uow.messaging.add_inbox(organization_id, idempotency_key, digest)
            if manifest.lifecycle == ManifestLifecycle.REVOKED and not accepted:
                return manifest
            revoked = manifest.transition(ManifestLifecycle.REVOKED)
            uow.publication.save_manifest(revoked)
            event_id = _digest("L2-M08-REVOKE", organization_id, idempotency_key)
            uow.messaging.add_outbox(
                organization_id,
                OutboxRecord(
                    event_id=event_id,
                    aggregate_id=manifest_id,
                    event_type="layer2.artifact-manifest.revoked.v1",
                    payload_ref=f"manifest://{manifest_id}",
                    payload={
                        "manifest_id": manifest_id,
                        "reason_code": command.reason_code,
                        "incident_ref": command.incident_ref,
                    },
                ),
            )
            uow.commit()
        intent = next(
            (
                value
                for value in (self._intent_for_manifest(organization_id, manifest_id),)
                if value is not None
            ),
            None,
        )
        if intent is not None:
            self._bridge.apply_lifecycle(
                PublicationLifecycleCommandV3(
                    command_id=idempotency_key,
                    organization_id=organization_id,
                    publication_key=intent.publication_key,
                    manifest_ref=ExactRefV3(
                        id=manifest_id,
                        version=expected_version,
                        checksum=revoked.content_checksum,
                    ),
                    action="REVOKE",
                    reason_code=reason_code,
                    incident_ref=ExactRefV3(
                        id=incident_ref,
                        version=1,
                        checksum=_digest(incident_ref),
                    ),
                )
            )
        return revoked

    def _intent_for_manifest(
        self, organization_id: str, manifest_id: str
    ) -> PublicationIntent | None:
        with self._uow_factory() as uow:
            manifest = uow.publication.get_manifest(organization_id, manifest_id)
            if manifest is None:
                return None
            # Stable key is derivable from immutable manifest identity/checksum.
            _, derived = prepare(
                replace(manifest, lifecycle=ManifestLifecycle.DRAFT),
                uow.db_now() + timedelta(minutes=15),
            )
            return uow.publication.get_intent(organization_id, derived.publication_key)

    def visible_manifest(self, organization_id: str, scope_key: str) -> ArtifactManifest | None:
        with self._uow_factory() as uow:
            head = uow.publication.get_head(organization_id, scope_key)
            if head is None or head.manifest_id is None:
                return None
            manifest = uow.publication.get_manifest(organization_id, head.manifest_id)
            if manifest is None or manifest.lifecycle != ManifestLifecycle.PUBLISHED:
                return None
            return manifest

    def published_binding(
        self, organization_id: str, manifest_id: str
    ) -> PublishedManifestBindingV1 | None:
        intent = self._intent_for_manifest(organization_id, manifest_id)
        if intent is None:
            return None
        with self._uow_factory() as uow:
            manifest = uow.publication.get_manifest(organization_id, manifest_id)
            if manifest is None or manifest.lifecycle != ManifestLifecycle.PUBLISHED:
                return None
            head = uow.publication.get_head(organization_id, manifest.scope_key)
            if head is None or head.manifest_id != manifest_id:
                return None
            receipts = uow.publication.list_receipts(
                organization_id, intent.publication_key, limit=500
            )
            desired = self._entries(manifest)
            verify_receipts(
                organization_id,
                intent.publication_key,
                manifest_id,
                desired,
                receipts,
            )
            return PublishedManifestBindingV1(
                organization_id=organization_id,
                root_run_id=UUID(manifest.root_run_id),
                generation=manifest.generation,
                manifest_ref=ExactRefV1(
                    id=manifest.manifest_id,
                    version=manifest.version,
                    checksum=manifest.content_checksum,
                ),
                publication_key=intent.publication_key,
                receipt_set_root=self._entries_root(manifest),
                receipt_count=len(receipts),
                completeness=manifest.completeness,  # type: ignore[arg-type]
            )


__all__ = ["DurablePublicationService"]
