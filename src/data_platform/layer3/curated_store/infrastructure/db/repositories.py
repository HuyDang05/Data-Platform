"""Insert-only bulk page and visibility repositories."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import insert, select, tuple_, update
from sqlalchemy.orm import Session

from data_platform.layer3.curated_store.domain.artifacts import (
    ArtifactState,
    CuratedArtifactVersion,
)
from data_platform.layer3.curated_store.domain.errors import IntegrityConflict
from data_platform.layer3.curated_store.domain.integrity import PageIdentity, PageReceipt
from data_platform.layer3.curated_store.domain.membership import (
    CurrentScopeProjection,
    ManifestBinding,
    MembershipState,
    ObjectMembership,
)
from data_platform.layer3.curated_store.ports import PageCommitResult
from data_platform.layer3.curated_store.public.v1 import CuratedWriteRequestV1

from .models import (
    ARTIFACT_VERSIONS,
    CURATED_OBJECTS,
    CURRENT_PROJECTIONS,
    MANIFEST_BINDINGS,
    MEMBERSHIPS,
    PAGE_RECEIPTS,
    VISIBILITY_COMMANDS,
)


def _object_identity(item: object) -> str:
    for name in (
        "row_key",
        "element_id",
        "entity_id",
        "member_version_id",
        "relation_id",
        "fact_id",
    ):
        value = getattr(item, name, None)
        if value:
            document_id = getattr(item, "document_id", None)
            return f"{document_id}:{value}" if name == "element_id" and document_id else str(value)
    raise ValueError("curated item has no stable identity")


class SqlCuratedRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get_page(self, identity: PageIdentity) -> PageReceipt | None:
        row = (
            self._session.execute(
                select(PAGE_RECEIPTS).where(
                    PAGE_RECEIPTS.c.organization_id == identity.organization_id,
                    PAGE_RECEIPTS.c.manifest_id == identity.manifest_id,
                    PAGE_RECEIPTS.c.manifest_version == identity.manifest_version,
                    PAGE_RECEIPTS.c.group_kind == identity.group_kind,
                    PAGE_RECEIPTS.c.artifact_id == identity.artifact_id,
                    PAGE_RECEIPTS.c.artifact_version == identity.artifact_version,
                    PAGE_RECEIPTS.c.page_key == identity.page_key,
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return PageReceipt(
            identity,
            row["page_checksum"],
            row["item_count"],
            row["item_root"],
            row["inserted_count"],
            row["unchanged_count"],
            row["validation_receipt_id"],
            row["validation_receipt_checksum"],
            row["idempotency_key_hash"],
            row["committed_at"],
            row["correlation_id"],
        )

    def get_artifact(
        self, organization_id: str, artifact_id: str, artifact_version: int
    ) -> CuratedArtifactVersion | None:
        row = (
            self._session.execute(
                select(ARTIFACT_VERSIONS).where(
                    ARTIFACT_VERSIONS.c.organization_id == organization_id,
                    ARTIFACT_VERSIONS.c.artifact_id == artifact_id,
                    ARTIFACT_VERSIONS.c.artifact_version == artifact_version,
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return CuratedArtifactVersion(
            row["organization_id"],
            row["artifact_id"],
            row["artifact_version"],
            row["artifact_checksum"],
            row["group_kind"],
            row["producer_module"],
            row["expected_item_count"],
            row["expected_root"],
            ArtifactState(row["state"]),
            row["verified_item_count"],
            row["verified_root"],
        )

    def commit_page(
        self,
        artifact: CuratedArtifactVersion,
        receipt: PageReceipt,
        request: CuratedWriteRequestV1,
    ) -> PageCommitResult:
        existing_artifact = self.get_artifact(
            artifact.organization_id, artifact.artifact_id, artifact.artifact_version
        )
        if existing_artifact is None:
            self._session.execute(
                insert(ARTIFACT_VERSIONS).values(
                    organization_id=artifact.organization_id,
                    artifact_id=artifact.artifact_id,
                    artifact_version=artifact.artifact_version,
                    artifact_checksum=artifact.artifact_checksum,
                    group_kind=artifact.group_kind,
                    producer_module=artifact.producer_module,
                    contract_name=f"data-platform.{artifact.producer_module.lower()}",
                    contract_version="candidate",
                    expected_item_count=artifact.expected_item_count,
                    expected_root=artifact.expected_root,
                    state=artifact.state.value,
                    created_at=receipt.committed_at,
                )
            )
        elif existing_artifact.artifact_checksum != artifact.artifact_checksum:
            raise IntegrityConflict()

        manifest_exists = self._session.execute(
            select(MANIFEST_BINDINGS.c.row_id).where(
                MANIFEST_BINDINGS.c.organization_id == request.organization_id,
                MANIFEST_BINDINGS.c.manifest_id == request.manifest_id,
                MANIFEST_BINDINGS.c.manifest_version == request.manifest_version,
            )
        ).scalar_one_or_none()
        if manifest_exists is None:
            self._session.execute(
                insert(MANIFEST_BINDINGS).values(
                    organization_id=request.organization_id,
                    scope_key=request.scope_key,
                    manifest_id=request.manifest_id,
                    manifest_version=request.manifest_version,
                    manifest_checksum=request.manifest_checksum,
                    lifecycle="PUBLISHED",
                    completeness="COMPLETE",
                    route_reference=request.reference_validation_receipt.receipt_id,
                    registered_at=receipt.committed_at,
                    correlation_id=request.correlation_id,
                )
            )

        keyed_items = tuple(
            ((item.item_type, _object_identity(item), item.item_version), item)
            for item in request.items
        )
        keys = tuple(key for key, _ in keyed_items)
        existing_objects = {
            (row.object_kind, row.object_identity, row.object_version): row.artifact_checksum
            for row in self._session.execute(
                select(
                    CURATED_OBJECTS.c.object_kind,
                    CURATED_OBJECTS.c.object_identity,
                    CURATED_OBJECTS.c.object_version,
                    CURATED_OBJECTS.c.artifact_checksum,
                ).where(
                    CURATED_OBJECTS.c.organization_id == request.organization_id,
                    tuple_(
                        CURATED_OBJECTS.c.object_kind,
                        CURATED_OBJECTS.c.object_identity,
                        CURATED_OBJECTS.c.object_version,
                    ).in_(keys),
                )
            )
        }
        existing_memberships = {
            (row.object_kind, row.object_identity, row.object_version)
            for row in self._session.execute(
                select(
                    MEMBERSHIPS.c.object_kind,
                    MEMBERSHIPS.c.object_identity,
                    MEMBERSHIPS.c.object_version,
                ).where(
                    MEMBERSHIPS.c.organization_id == request.organization_id,
                    MEMBERSHIPS.c.manifest_id == request.manifest_id,
                    MEMBERSHIPS.c.manifest_version == request.manifest_version,
                    tuple_(
                        MEMBERSHIPS.c.object_kind,
                        MEMBERSHIPS.c.object_identity,
                        MEMBERSHIPS.c.object_version,
                    ).in_(keys),
                )
            )
        }
        object_values: list[dict[str, object]] = []
        membership_values: list[dict[str, object]] = []
        unchanged_count = 0
        for key, item in keyed_items:
            existing_checksum = existing_objects.get(key)
            if existing_checksum is None:
                object_values.append(
                    {
                        "organization_id": request.organization_id,
                        "object_kind": key[0],
                        "object_identity": key[1],
                        "object_version": key[2],
                        "artifact_id": request.artifact_id,
                        "artifact_version": request.artifact_version,
                        "artifact_checksum": request.artifact_checksum,
                        "body": item.model_dump(mode="json"),
                    }
                )
            elif existing_checksum == request.artifact_checksum:
                unchanged_count += 1
            else:
                raise IntegrityConflict("curated object version checksum conflict")
            if key not in existing_memberships:
                membership_values.append(
                    {
                        "organization_id": request.organization_id,
                        "manifest_id": request.manifest_id,
                        "manifest_version": request.manifest_version,
                        "object_kind": key[0],
                        "object_identity": key[1],
                        "object_version": key[2],
                        "artifact_id": request.artifact_id,
                        "artifact_version": request.artifact_version,
                        "state": MembershipState.MATERIALIZED.value,
                    }
                )
        if object_values:
            self._session.execute(insert(CURATED_OBJECTS), object_values)
        if membership_values:
            self._session.execute(insert(MEMBERSHIPS), membership_values)
        inserted_count = len(object_values)

        self._session.execute(
            insert(PAGE_RECEIPTS).values(
                organization_id=receipt.identity.organization_id,
                manifest_id=receipt.identity.manifest_id,
                manifest_version=receipt.identity.manifest_version,
                group_kind=receipt.identity.group_kind,
                artifact_id=receipt.identity.artifact_id,
                artifact_version=receipt.identity.artifact_version,
                page_key=receipt.identity.page_key,
                page_number=request.page_number,
                page_checksum=receipt.page_checksum,
                item_count=receipt.item_count,
                item_root=receipt.item_root,
                inserted_count=inserted_count,
                unchanged_count=unchanged_count,
                validation_receipt_id=receipt.reference_validation_receipt_id,
                validation_receipt_checksum=receipt.reference_validation_receipt_checksum,
                idempotency_key_hash=receipt.idempotency_key_hash,
                committed_at=receipt.committed_at,
                correlation_id=receipt.correlation_id,
            )
        )
        if (
            receipt.item_count == artifact.expected_item_count
            and receipt.item_root == artifact.expected_root
        ):
            self._session.execute(
                update(ARTIFACT_VERSIONS)
                .where(
                    ARTIFACT_VERSIONS.c.organization_id == artifact.organization_id,
                    ARTIFACT_VERSIONS.c.artifact_id == artifact.artifact_id,
                    ARTIFACT_VERSIONS.c.artifact_version == artifact.artifact_version,
                )
                .values(
                    state=ArtifactState.VERIFIED.value,
                    verified_item_count=receipt.item_count,
                    verified_root=receipt.item_root,
                    verified_at=receipt.committed_at,
                )
            )
        self._session.commit()
        return PageCommitResult(inserted_count, unchanged_count)

    def get_projection(self, organization_id: str, scope_key: str) -> CurrentScopeProjection | None:
        row = (
            self._session.execute(
                select(CURRENT_PROJECTIONS).where(
                    CURRENT_PROJECTIONS.c.organization_id == organization_id,
                    CURRENT_PROJECTIONS.c.scope_key == scope_key,
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return CurrentScopeProjection(
            row["organization_id"],
            row["scope_key"],
            row["manifest_id"],
            row["manifest_version"],
            row["manifest_checksum"],
            row["receipt_id"],
            row["receipt_checksum"],
            row["projection_version"],
            row["activated_at"],
            row["correlation_id"],
        )

    def get_manifest(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> ManifestBinding | None:
        row = (
            self._session.execute(
                select(MANIFEST_BINDINGS).where(
                    MANIFEST_BINDINGS.c.organization_id == organization_id,
                    MANIFEST_BINDINGS.c.manifest_id == manifest_id,
                    MANIFEST_BINDINGS.c.manifest_version == manifest_version,
                )
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return ManifestBinding(
            row["organization_id"],
            row["scope_key"],
            row["manifest_id"],
            row["manifest_version"],
            row["manifest_checksum"],
            row["lifecycle"],
            row["completeness"],
            row["route_reference"],
            row["registered_at"],
            row["correlation_id"],
        )

    def is_manifest_verified(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> bool:
        states = (
            self._session.execute(
                select(ARTIFACT_VERSIONS.c.state)
                .join(
                    MEMBERSHIPS,
                    (MEMBERSHIPS.c.organization_id == ARTIFACT_VERSIONS.c.organization_id)
                    & (MEMBERSHIPS.c.artifact_id == ARTIFACT_VERSIONS.c.artifact_id)
                    & (MEMBERSHIPS.c.artifact_version == ARTIFACT_VERSIONS.c.artifact_version),
                )
                .where(
                    MEMBERSHIPS.c.organization_id == organization_id,
                    MEMBERSHIPS.c.manifest_id == manifest_id,
                    MEMBERSHIPS.c.manifest_version == manifest_version,
                )
            )
            .scalars()
            .all()
        )
        return bool(states) and all(state == ArtifactState.VERIFIED.value for state in states)

    def list_memberships(
        self, organization_id: str, scope_key: str
    ) -> tuple[ObjectMembership, ...]:
        rows = (
            self._session.execute(
                select(MEMBERSHIPS, MANIFEST_BINDINGS)
                .join(
                    MANIFEST_BINDINGS,
                    (MANIFEST_BINDINGS.c.organization_id == MEMBERSHIPS.c.organization_id)
                    & (MANIFEST_BINDINGS.c.manifest_id == MEMBERSHIPS.c.manifest_id)
                    & (MANIFEST_BINDINGS.c.manifest_version == MEMBERSHIPS.c.manifest_version),
                )
                .where(
                    MEMBERSHIPS.c.organization_id == organization_id,
                    MANIFEST_BINDINGS.c.scope_key == scope_key,
                )
            )
            .mappings()
            .all()
        )
        values: list[ObjectMembership] = []
        for row in rows:
            manifest = ManifestBinding(
                row["organization_id"],
                row["scope_key"],
                row["manifest_id"],
                row["manifest_version"],
                row["manifest_checksum"],
                row["lifecycle"],
                row["completeness"],
                row["route_reference"],
                row["registered_at"],
                row["correlation_id"],
            )
            values.append(
                ObjectMembership(
                    manifest,
                    row["object_kind"],
                    row["object_identity"],
                    row["object_version"],
                    row["artifact_id"],
                    row["artifact_version"],
                    MembershipState(row["state"]),
                    row["valid_from"],
                    row["tombstoned_at"],
                )
            )
        return tuple(values)

    def apply_projection(
        self,
        projection: CurrentScopeProjection,
        memberships: tuple[ObjectMembership, ...],
        *,
        command_id: str,
        command_checksum: str,
    ) -> None:
        existing = self.get_projection(projection.organization_id, projection.scope_key)
        values = {
            "manifest_id": projection.manifest_id,
            "manifest_version": projection.manifest_version,
            "manifest_checksum": projection.manifest_checksum,
            "receipt_id": projection.receipt_id,
            "receipt_checksum": projection.receipt_checksum,
            "projection_version": projection.projection_version,
            "activated_at": projection.activated_at,
            "correlation_id": projection.correlation_id,
        }
        if existing is None:
            self._session.execute(
                insert(CURRENT_PROJECTIONS).values(
                    organization_id=projection.organization_id,
                    scope_key=projection.scope_key,
                    **values,
                )
            )
        else:
            result = self._session.execute(
                update(CURRENT_PROJECTIONS)
                .where(
                    CURRENT_PROJECTIONS.c.organization_id == projection.organization_id,
                    CURRENT_PROJECTIONS.c.scope_key == projection.scope_key,
                    CURRENT_PROJECTIONS.c.projection_version == existing.projection_version,
                )
                .values(**values)
            )
            if getattr(result, "rowcount", 0) != 1:
                raise IntegrityConflict("visibility compare-and-swap conflict")
        for membership in memberships:
            self._session.execute(
                update(MEMBERSHIPS)
                .where(
                    MEMBERSHIPS.c.organization_id == membership.manifest.organization_id,
                    MEMBERSHIPS.c.manifest_id == membership.manifest.manifest_id,
                    MEMBERSHIPS.c.manifest_version == membership.manifest.manifest_version,
                    MEMBERSHIPS.c.object_kind == membership.object_kind,
                    MEMBERSHIPS.c.object_identity == membership.object_identity,
                    MEMBERSHIPS.c.object_version == membership.object_version,
                )
                .values(
                    state=membership.state.value,
                    valid_from=membership.valid_from,
                    tombstoned_at=membership.tombstoned_at,
                )
            )
        self._session.execute(
            insert(VISIBILITY_COMMANDS).values(
                command_id=command_id,
                command_checksum=command_checksum,
                organization_id=projection.organization_id,
                scope_key=projection.scope_key,
                status="APPLIED",
                projection_version=projection.projection_version,
                applied_at=datetime.now(UTC),
            )
        )
        self._session.commit()

    def get_command_result(self, command_id: str, command_checksum: str) -> object | None:
        row = (
            self._session.execute(
                select(VISIBILITY_COMMANDS).where(VISIBILITY_COMMANDS.c.command_id == command_id)
            )
            .mappings()
            .one_or_none()
        )
        if row is not None and row["command_checksum"] != command_checksum:
            raise IntegrityConflict("visibility command checksum conflict")
        return row


__all__ = ["SqlCuratedRepository"]
