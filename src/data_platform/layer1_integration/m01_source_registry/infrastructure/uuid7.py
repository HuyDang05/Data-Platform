"""Injectable UUIDv7 generator."""

from uuid import UUID

from uuid6 import uuid7


class SystemUuid7Generator:
    def __call__(self) -> UUID:
        return uuid7()
