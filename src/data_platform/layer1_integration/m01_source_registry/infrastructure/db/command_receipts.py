"""SQL command receipt persistence."""

from __future__ import annotations

from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from data_platform.layer1_integration.m01_source_registry.application.models import (
    CommandReceipt,
    CommandResult,
)
from data_platform.layer1_integration.m01_source_registry.infrastructure.db.models import (
    CommandReceiptRow,
)


class SqlCommandReceiptStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, organization_id: str, command_kind: str, key: str) -> CommandReceipt | None:
        row = self._session.execute(
            select(CommandReceiptRow).where(
                CommandReceiptRow.organization_id == organization_id,
                CommandReceiptRow.command_kind == command_kind,
                CommandReceiptRow.idempotency_key == key,
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        return CommandReceipt(
            organization_id=row.organization_id,
            command_kind=row.command_kind,
            idempotency_key=row.idempotency_key,
            request_hash=row.request_hash,
            result=CommandResult(
                row.response_status,
                dict(row.response_body),
                row.result_etag,
                row.result_location,
            ),
            created_at=row.created_at,
            expires_at=row.expires_at,
        )

    def add(self, receipt: CommandReceipt) -> None:
        self._session.add(
            CommandReceiptRow(
                receipt_id=uuid4(),
                organization_id=receipt.organization_id,
                command_kind=receipt.command_kind,
                idempotency_key=receipt.idempotency_key,
                request_hash=receipt.request_hash,
                response_status=receipt.result.status_code,
                response_body=receipt.result.body,
                result_etag=receipt.result.etag,
                result_location=receipt.result.location,
                created_at=receipt.created_at,
                expires_at=receipt.expires_at,
            )
        )
