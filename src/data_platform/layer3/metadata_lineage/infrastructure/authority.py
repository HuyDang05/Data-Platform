"""Compatibility client exposing real M04 catalog truth to existing M01-M03 adapters."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import insert, select, update
from sqlalchemy.orm import Session

from .db.models import CHECKPOINTS, HEADS, JOBS, RECEIPTS, ROUTES, SOURCE_REFERENCES


class CatalogAuthorityClient:
    def __init__(self, session: Session) -> None:
        self._session = session

    def validate_references(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> dict[str, Any]:
        receipt = (
            self._session.execute(
                select(RECEIPTS).where(
                    RECEIPTS.c.organization_id == organization_id,
                    RECEIPTS.c.receipt_id == receipt_id,
                    RECEIPTS.c.receipt_checksum == receipt_checksum,
                )
            )
            .mappings()
            .one_or_none()
        )
        resolved = (
            tuple(
                self._session.execute(
                    select(SOURCE_REFERENCES.c.source_reference_id).where(
                        SOURCE_REFERENCES.c.organization_id == organization_id,
                        SOURCE_REFERENCES.c.source_reference_id.in_(reference_ids),
                    )
                ).scalars()
            )
            if reference_ids
            else ()
        )
        valid = (
            receipt is not None
            and receipt["reference_root"] == reference_set_root
            and set(reference_ids).issubset(resolved)
        )
        return {
            "organization_id": organization_id,
            "receipt_id": receipt_id,
            "receipt_checksum": receipt_checksum,
            "resolved_reference_ids": resolved,
            "valid": valid,
            "safe_code": None if valid else "REFERENCE_NOT_VERIFIED",
        }

    def read_checkpoint(self, *, route_id: str, organization_id: str) -> dict[str, Any] | None:
        row = (
            self._session.execute(
                select(CHECKPOINTS, ROUTES.c.job_id)
                .join(ROUTES, ROUTES.c.route_key == CHECKPOINTS.c.route_key)
                .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
                .where(ROUTES.c.route_key == route_id, JOBS.c.organization_id == organization_id)
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            return None
        return {
            "organization_id": organization_id,
            "route_id": route_id,
            "last_committed_page": row["page_number"],
            "last_item_root": row["accumulated_root"],
        }

    def acknowledge_page(
        self, *, route_id: str, organization_id: str, page_number: int, item_root: str
    ) -> None:
        route = self._session.execute(
            select(ROUTES.c.job_id)
            .join(JOBS, JOBS.c.job_id == ROUTES.c.job_id)
            .where(ROUTES.c.route_key == route_id, JOBS.c.organization_id == organization_id)
        ).scalar_one()
        job = self._session.execute(select(JOBS).where(JOBS.c.job_id == route)).mappings().one()
        values = {
            "page_number": page_number,
            "page_checksum": item_root,
            "accumulated_count": 0,
            "accumulated_root": item_root,
            "lease_revision": job["lease_revision"],
            "fence": job["fence"],
            "recorded_at": datetime.now(UTC),
        }
        existing = self._session.execute(
            select(CHECKPOINTS.c.page_number).where(
                CHECKPOINTS.c.job_id == route, CHECKPOINTS.c.route_key == route_id
            )
        ).scalar_one_or_none()
        if existing is None:
            self._session.execute(
                insert(CHECKPOINTS).values(job_id=route, route_key=route_id, **values)
            )
        elif page_number > existing:
            self._session.execute(
                update(CHECKPOINTS)
                .where(
                    CHECKPOINTS.c.job_id == route,
                    CHECKPOINTS.c.route_key == route_id,
                    CHECKPOINTS.c.lease_revision == job["lease_revision"],
                    CHECKPOINTS.c.fence == job["fence"],
                )
                .values(**values)
            )

    def read_receipt(self, *, organization_id: str, receipt_id: str) -> dict[str, Any] | None:
        row = (
            self._session.execute(
                select(RECEIPTS).where(
                    RECEIPTS.c.organization_id == organization_id,
                    RECEIPTS.c.receipt_id == receipt_id,
                )
            )
            .mappings()
            .one_or_none()
        )
        return None if row is None else dict(row)

    def current_token(self, organization_id: str, scope_key: str) -> str:
        token = self._session.execute(
            select(HEADS.c.head_token).where(
                HEADS.c.organization_id == organization_id, HEADS.c.scope_key == scope_key
            )
        ).scalar_one_or_none()
        if token is None:
            raise RuntimeError("L3_M04_HEAD_NOT_READY")
        return str(token)


__all__ = ["CatalogAuthorityClient"]
