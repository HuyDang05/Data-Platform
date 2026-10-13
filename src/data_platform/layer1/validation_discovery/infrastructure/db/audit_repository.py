"""Append-only sanitized audit persistence."""

from sqlalchemy.orm import Session

from .models import AuditEventRow


class SqlAuditRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def append(self, row: AuditEventRow) -> None:
        self._session.add(row)

    def update(self, _row: AuditEventRow) -> None:
        raise TypeError("M03 audit events are append-only")

    def delete(self, _row: AuditEventRow) -> None:
        raise TypeError("M03 audit events are append-only")
