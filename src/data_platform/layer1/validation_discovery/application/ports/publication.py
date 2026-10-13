"""Opaque atomic publication coordinator boundary."""

from __future__ import annotations

from typing import Protocol

from ...contracts.v1 import M03PublicationFactV1


class AtomicPublicationCoordinator(Protocol):
    def publish(self, fact: M03PublicationFactV1, m03_participant: object) -> object: ...
