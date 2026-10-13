"""Provider-neutral cursor binding and validation."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from .descriptors import AdapterPin


class InvalidCursor(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class ProviderCursor:
    adapter_pin: AdapterPin
    source_id: UUID
    config_version_id: UUID
    run_id: UUID
    cursor_kind: str
    opaque_value: str
    checksum: str
    expires_at: datetime | None = None

    @classmethod
    def issue(
        cls,
        *,
        adapter_pin: AdapterPin,
        source_id: UUID,
        config_version_id: UUID,
        run_id: UUID,
        cursor_kind: str,
        opaque_value: str,
        expires_at: datetime | None = None,
    ) -> ProviderCursor:
        checksum = cursor_checksum(
            adapter_pin, source_id, config_version_id, run_id, cursor_kind, opaque_value, expires_at
        )
        return cls(
            adapter_pin,
            source_id,
            config_version_id,
            run_id,
            cursor_kind,
            opaque_value,
            checksum,
            expires_at,
        )

    def validate(
        self,
        *,
        adapter_pin: AdapterPin,
        source_id: UUID,
        config_version_id: UUID,
        run_id: UUID,
        now: datetime,
    ) -> None:
        expected = cursor_checksum(
            self.adapter_pin,
            self.source_id,
            self.config_version_id,
            self.run_id,
            self.cursor_kind,
            self.opaque_value,
            self.expires_at,
        )
        if self.checksum != expected:
            raise InvalidCursor("cursor is corrupt")
        if (self.adapter_pin, self.source_id, self.config_version_id, self.run_id) != (
            adapter_pin,
            source_id,
            config_version_id,
            run_id,
        ):
            raise InvalidCursor("cursor belongs to another operation")
        if self.expires_at is not None and now >= self.expires_at:
            raise InvalidCursor("cursor is expired")


def cursor_checksum(
    adapter_pin: AdapterPin,
    source_id: UUID,
    config_version_id: UUID,
    run_id: UUID,
    cursor_kind: str,
    opaque_value: str,
    expires_at: datetime | None,
) -> str:
    parts = (
        adapter_pin.key,
        adapter_pin.version,
        adapter_pin.checksum,
        str(source_id),
        str(config_version_id),
        str(run_id),
        cursor_kind,
        opaque_value,
        expires_at.isoformat() if expires_at else "",
    )
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()
