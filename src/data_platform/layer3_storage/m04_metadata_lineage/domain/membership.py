import base64
import json
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class HeadCandidate:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    receipt_completed: bool


@dataclass(frozen=True, slots=True)
class HeadToken:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str


@dataclass(frozen=True, slots=True)
class MaterializedHead:
    organization_id: str
    scope_key: str
    manifest_id: str
    manifest_version: int
    manifest_checksum: str
    receipt_id: str
    receipt_checksum: str
    token: str

    @staticmethod
    def parse_token(token: str) -> HeadToken:
        value = json.loads(base64.urlsafe_b64decode(token.encode()).decode())
        return HeadToken(**value)


def advance_head(current: MaterializedHead | None, candidate: HeadCandidate) -> MaterializedHead:
    if not candidate.receipt_completed:
        raise ValueError("HEAD_REQUIRES_COMPLETED_RECEIPT")
    if current is not None and candidate.manifest_version <= current.manifest_version:
        return current
    value = HeadToken(
        candidate.organization_id,
        candidate.scope_key,
        candidate.manifest_id,
        candidate.manifest_version,
        candidate.manifest_checksum,
    )
    token = base64.urlsafe_b64encode(
        json.dumps(
            value.__dict__
            if hasattr(value, "__dict__")
            else {field: getattr(value, field) for field in value.__dataclass_fields__},
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).decode()
    return MaterializedHead(
        candidate.organization_id,
        candidate.scope_key,
        candidate.manifest_id,
        candidate.manifest_version,
        candidate.manifest_checksum,
        candidate.receipt_id,
        candidate.receipt_checksum,
        token,
    )


@dataclass(frozen=True, slots=True)
class Membership:
    organization_id: str
    scope_key: str
    object_id: str
    state: str


def project_membership(
    existing: tuple[Membership, ...], organization_id: str, scope_key: str, current_ids: set[str]
) -> tuple[Membership, ...]:
    result: list[Membership] = []
    seen: set[str] = set()
    for item in existing:
        if item.organization_id == organization_id and item.scope_key == scope_key:
            state = "CURRENT" if item.object_id in current_ids else "HISTORICAL"
            result.append(Membership(item.organization_id, item.scope_key, item.object_id, state))
            seen.add(item.object_id)
        else:
            result.append(item)
    result.extend(
        Membership(organization_id, scope_key, object_id, "CURRENT")
        for object_id in sorted(current_ids - seen)
    )
    return tuple(result)


__all__ = [
    "HeadCandidate",
    "HeadToken",
    "MaterializedHead",
    "Membership",
    "advance_head",
    "project_membership",
]
