"""Refs/checksums-only message transport boundary."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol

SafeMessage = Mapping[str, str | int | bool | None]


class MessagePublisher(Protocol):
    def publish(self, topic: str, message: SafeMessage) -> None: ...


__all__ = ["MessagePublisher", "SafeMessage"]
