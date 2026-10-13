"""Scoped command and inbox receipt stores."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import CommandReceiptRow, InboxReceiptRow


class SqlReceiptStore:
    def __init__(self, session: Session) -> None:
        self._session = session

    def command(
        self, organization_id: str, command_kind: str, key: str
    ) -> CommandReceiptRow | None:
        return self._session.scalar(
            select(CommandReceiptRow).where(
                CommandReceiptRow.organization_id == organization_id,
                CommandReceiptRow.command_kind == command_kind,
                CommandReceiptRow.key == key,
            )
        )

    def inbox(self, producer: str, message_id: UUID) -> InboxReceiptRow | None:
        return self._session.scalar(
            select(InboxReceiptRow).where(
                InboxReceiptRow.producer == producer,
                InboxReceiptRow.message_id == message_id,
            )
        )

    def add(self, row: CommandReceiptRow | InboxReceiptRow) -> None:
        self._session.add(row)
