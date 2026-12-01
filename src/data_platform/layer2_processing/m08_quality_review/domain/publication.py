"""Publication intent and exact receipt-set verification."""

from dataclasses import dataclass, replace
from datetime import datetime

from .errors import PublicationIntegrityError


@dataclass(frozen=True, slots=True)
class DesiredReceipt:
    artifact_id: str
    version: int
    checksum: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class DurableReceipt:
    organization_id: str
    publication_key: str
    manifest_id: str
    artifact_id: str
    version: int
    checksum: str
    size_bytes: int
    status: str = "DURABLE"


def verify_receipts(
    org: str,
    key: str,
    manifest_id: str,
    desired: tuple[DesiredReceipt, ...],
    actual: tuple[DurableReceipt, ...],
) -> None:
    expected = {(x.artifact_id, x.version): (x.checksum, x.size_bytes) for x in desired}
    found: dict[tuple[str, int], tuple[str, int]] = {}
    for item in actual:
        identity = (item.artifact_id, item.version)
        if (
            item.organization_id != org
            or item.publication_key != key
            or item.manifest_id != manifest_id
            or item.status != "DURABLE"
            or identity in found
        ):
            raise PublicationIntegrityError("receipt identity/binding mismatch")
        found[identity] = (item.checksum, item.size_bytes)
    if expected != found:
        raise PublicationIntegrityError("receipt set is not exactly equal to desired set")


@dataclass(frozen=True, slots=True)
class PublicationIntent:
    publication_key: str
    manifest_id: str
    desired_checksum: str
    attempts: int
    deadline_at: datetime
    state: str = "PENDING"

    def retry(self, now: datetime) -> "PublicationIntent":
        if now >= self.deadline_at or self.attempts >= 3:
            return replace(self, state="PAUSED_DEPENDENCY")
        return replace(self, attempts=self.attempts + 1)


__all__ = ["DesiredReceipt", "DurableReceipt", "PublicationIntent", "verify_receipts"]
