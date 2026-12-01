"""Atomic membership/current-projection CAS and historical pin queries (L3-M02)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import and_, insert, select, tuple_, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    RetryableStoreError,
    VisibilityConflict,
)
from data_platform.layer3_storage.m02_vector_index.domain.membership import (
    CurrentScopeProjection,
    ManifestBinding,
    MembershipState,
    VectorMembership,
)

from .models import (
    ARTIFACT_VERSIONS,
    CURRENT_PROJECTIONS,
    MANIFEST_ARTIFACTS,
    MANIFEST_BINDINGS,
    MEMBERSHIPS,
    VISIBILITY_COMMANDS,
)
from .repositories import aware, manifest_from_row, projection_from_row


class SqlVisibilityRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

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
        return None if row is None else projection_from_row(row)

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
        return None if row is None else manifest_from_row(row)

    def manifest_artifact_states(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> tuple[str, ...]:
        rows = self._session.execute(
            select(ARTIFACT_VERSIONS.c.state)
            .join(
                MANIFEST_ARTIFACTS,
                and_(
                    MANIFEST_ARTIFACTS.c.organization_id == ARTIFACT_VERSIONS.c.organization_id,
                    MANIFEST_ARTIFACTS.c.artifact_id == ARTIFACT_VERSIONS.c.artifact_id,
                    MANIFEST_ARTIFACTS.c.artifact_version == ARTIFACT_VERSIONS.c.artifact_version,
                ),
            )
            .where(
                MANIFEST_ARTIFACTS.c.organization_id == organization_id,
                MANIFEST_ARTIFACTS.c.manifest_id == manifest_id,
                MANIFEST_ARTIFACTS.c.manifest_version == manifest_version,
            )
        ).scalars()
        return tuple(str(state) for state in rows)

    def list_memberships(
        self, organization_id: str, scope_key: str
    ) -> tuple[VectorMembership, ...]:
        rows = (
            self._session.execute(
                select(MEMBERSHIPS)
                .join(
                    MANIFEST_BINDINGS,
                    and_(
                        MANIFEST_BINDINGS.c.organization_id == MEMBERSHIPS.c.organization_id,
                        MANIFEST_BINDINGS.c.manifest_id == MEMBERSHIPS.c.manifest_id,
                        MANIFEST_BINDINGS.c.manifest_version == MEMBERSHIPS.c.manifest_version,
                    ),
                )
                .where(
                    MEMBERSHIPS.c.organization_id == organization_id,
                    MANIFEST_BINDINGS.c.scope_key == scope_key,
                )
                .order_by(MEMBERSHIPS.c.row_id)
            )
            .mappings()
            .all()
        )
        return tuple(
            VectorMembership(
                row["organization_id"],
                row["manifest_id"],
                row["manifest_version"],
                row["item_kind"],
                row["item_id"],
                row["item_version"],
                row["artifact_id"],
                row["artifact_version"],
                MembershipState(row["state"]),
                aware(row["valid_from"]),
                aware(row["tombstoned_at"]),
            )
            for row in rows
        )

    def apply_projection(
        self,
        projection: CurrentScopeProjection,
        memberships: tuple[VectorMembership, ...],
        *,
        expected_projection_version: int,
        command_id: str,
        command_checksum: str,
    ) -> None:
        """Projection CAS + membership changes + command record in one transaction."""
        values = {
            "manifest_id": projection.manifest_id,
            "manifest_version": projection.manifest_version,
            "manifest_checksum": projection.manifest_checksum,
            "receipt_id": projection.receipt_id,
            "receipt_checksum": projection.receipt_checksum,
            "projection_version": projection.projection_version,
            "activated_at": projection.activated_at,
            "revoked_at": projection.revoked_at,
            "correlation_id": projection.correlation_id,
        }
        try:
            if expected_projection_version == 0:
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
                        CURRENT_PROJECTIONS.c.projection_version == expected_projection_version,
                    )
                    .values(**values)
                )
                if getattr(result, "rowcount", 0) != 1:
                    raise VisibilityConflict()
            # Grouped by new values, chunked keys: one UPDATE per ~1000 memberships.
            groups: dict[tuple[object, ...], list[tuple[str, str, int]]] = {}
            for membership in memberships:
                group = (
                    membership.organization_id,
                    membership.manifest_id,
                    membership.manifest_version,
                    membership.state.value,
                    membership.valid_from,
                    membership.tombstoned_at,
                )
                groups.setdefault(group, []).append(
                    (membership.item_kind, membership.item_id, membership.item_version)
                )
            for (org, manifest_id, version, state, valid_from, tomb), keys in groups.items():
                for start in range(0, len(keys), 1000):
                    self._session.execute(
                        update(MEMBERSHIPS)
                        .where(
                            MEMBERSHIPS.c.organization_id == org,
                            MEMBERSHIPS.c.manifest_id == manifest_id,
                            MEMBERSHIPS.c.manifest_version == version,
                            tuple_(
                                MEMBERSHIPS.c.item_kind,
                                MEMBERSHIPS.c.item_id,
                                MEMBERSHIPS.c.item_version,
                            ).in_(keys[start : start + 1000]),
                        )
                        .values(state=state, valid_from=valid_from, tombstoned_at=tomb)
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
        except VisibilityConflict:
            self._session.rollback()
            raise
        except IntegrityError as error:
            self._session.rollback()
            raise VisibilityConflict("concurrent visibility change") from error
        except OperationalError as error:
            self._session.rollback()
            raise RetryableStoreError() from error

    def get_command(self, command_id: str) -> tuple[str, int] | None:
        row = self._session.execute(
            select(
                VISIBILITY_COMMANDS.c.command_checksum, VISIBILITY_COMMANDS.c.projection_version
            ).where(VISIBILITY_COMMANDS.c.command_id == command_id)
        ).one_or_none()
        return None if row is None else (str(row[0]), int(row[1]))


__all__ = ["SqlVisibilityRepository"]
