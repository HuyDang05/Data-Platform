"""Composition-owned one-commit publication transaction."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, sessionmaker

from ...contracts.v1 import M03PublicationFactV1


class SqlAtomicPublicationCoordinator:
    def __init__(self, session_factory: sessionmaker[Session], m01_participant: Any) -> None:
        self._session_factory = session_factory
        self._m01_participant = m01_participant

    def publish(self, fact: M03PublicationFactV1, m03_participant: Any) -> object:
        with self._session_factory.begin() as session:
            m01_prepare = self._m01_participant.prepare
            m03_prepare = m03_participant.prepare
            first = m01_prepare(fact, session)
            second = m03_prepare(fact, session)
            return first, second
