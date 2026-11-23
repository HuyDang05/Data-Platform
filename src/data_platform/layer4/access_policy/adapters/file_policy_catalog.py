"""Owner-authored, versioned access-policy file for L4-M08 (replaces the PoC fixture catalog).

The file is reviewed and versioned with the code. It is loaded once at composition time, strictly
validated (unknown fields are rejected) and fingerprinted: each organization policy gets a
deterministic ``sha256:`` checksum over its canonical content and the file revision, so every M08
decision, context and audit record names the exact policy text that produced it. Changing the
policy means editing the file, raising ``revision`` and restarting; nothing is mutable at runtime.

``store_access`` is the reviewed translation from Layer 4 principal roles to the read roles each
Layer 3 store authorizes, plus the store purpose L3-M04 accepts. Retrievers use it instead of
hard-coding store roles, and a role absent from the mapping gets no store role at all.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from ..domain.fingerprints import fingerprint
from ..public.v1 import ObligationV1, PolicySnapshotV1, TypedGrantSetV1
from ..public.v1.common import StrictContract, Text

StoreRole = Literal[
    "analyst",
    "curated-reader",
    "curated-auditor",
    "retrieval-reader",
    "vector-reader",
    "vector-auditor",
    "GRAPH_READ",
    "admin",
    "ADMIN",
]


class StoreRolesV1(StrictContract):
    curated: tuple[StoreRole, ...] = ()
    vector: tuple[StoreRole, ...] = ()
    graph: tuple[StoreRole, ...] = ()
    #: Roles that may see CONFIDENTIAL/RESTRICTED curated values (L3-M01 ``pii`` data scope).
    pii: bool = False


#: Layer 3 store purpose codes (e.g. ``ANALYTICS_READ``), not Layer 4 policy identifiers.
StorePurpose = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[A-Z][A-Z0-9_]*$")]


class StoreAccessProfileV1(StrictContract):
    store_purpose: StorePurpose = "ANALYTICS_READ"
    role_mappings: dict[Text, StoreRolesV1] = Field(min_length=1, max_length=32)

    def roles_for(self, principal_roles: tuple[str, ...]) -> StoreRolesV1:
        """Union of the store roles of every mapped principal role (unmapped roles add none)."""
        curated: set[str] = set()
        vector: set[str] = set()
        graph: set[str] = set()
        pii = False
        for role in principal_roles:
            mapped = self.role_mappings.get(role)
            if mapped is None:
                continue
            curated.update(mapped.curated)
            vector.update(mapped.vector)
            graph.update(mapped.graph)
            pii = pii or mapped.pii
        return StoreRolesV1.model_validate(
            {
                "curated": tuple(sorted(curated)),
                "vector": tuple(sorted(vector)),
                "graph": tuple(sorted(graph)),
                "pii": pii,
            }
        )


class OrganizationPolicyV1(StrictContract):
    organization_id: Text
    policy_id: Text
    effective_from: datetime
    effective_until: datetime
    active: bool = True
    revoked_at: datetime | None = None
    purposes: tuple[Text, ...] = Field(min_length=1, max_length=100)
    grants: TypedGrantSetV1
    obligations: tuple[ObligationV1, ...] = Field(default=(), max_length=64)

    @model_validator(mode="after")
    def valid_policy(self) -> Self:
        if self.effective_until <= self.effective_from:
            raise ValueError("policy effectivity window must be increasing")
        if any(value.tzinfo is None for value in (self.effective_from, self.effective_until)):
            raise ValueError("policy effectivity must be timezone-aware")
        if not self.grants.scopes:
            raise ValueError("a policy must grant at least one explicit scope")
        return self


class AccessPolicyFileV1(StrictContract):
    contract: Literal["data-platform.l4.m08.access-policy-file.v1"] = (
        "data-platform.l4.m08.access-policy-file.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    revision: int = Field(ge=1)
    organizations: tuple[OrganizationPolicyV1, ...] = Field(min_length=1, max_length=32)
    store_access: StoreAccessProfileV1

    @model_validator(mode="after")
    def unique_organizations(self) -> Self:
        organizations = [item.organization_id for item in self.organizations]
        policies = [item.policy_id for item in self.organizations]
        if len(set(organizations)) != len(organizations) or len(set(policies)) != len(policies):
            raise ValueError("one policy per organization and unique policy ids are required")
        return self


def _snapshot(document: AccessPolicyFileV1, item: OrganizationPolicyV1) -> PolicySnapshotV1:
    content = item.model_dump(mode="json")
    checksum = fingerprint({"revision": document.revision, "policy": content})
    return PolicySnapshotV1(
        policy_id=item.policy_id,
        revision=document.revision,
        checksum=checksum,
        organization_id=item.organization_id,
        effective_from=item.effective_from,
        effective_until=item.effective_until,
        active=item.active,
        revoked_at=item.revoked_at,
        source_kind="OWNER",
        owner_contract_version="1.0",
        purposes=item.purposes,
        grants=item.grants,
        obligations=item.obligations,
    )


class FilePolicyCatalog:
    """Immutable policy reader over one validated, fingerprinted policy file."""

    def __init__(self, document: AccessPolicyFileV1) -> None:
        self._document = document
        index = {item.organization_id: _snapshot(document, item) for item in document.organizations}
        self._policies = MappingProxyType(index)
        self.file_checksum = fingerprint(document.model_dump(mode="json"))

    @classmethod
    def load(cls, path: Path) -> FilePolicyCatalog:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(AccessPolicyFileV1.model_validate(raw))

    @property
    def revision(self) -> int:
        return self._document.revision

    @property
    def store_access(self) -> StoreAccessProfileV1:
        return self._document.store_access

    def policy_for(self, organization_id: str) -> PolicySnapshotV1 | None:
        return self._policies.get(organization_id)

    async def read_active(self, organization_id: str) -> PolicySnapshotV1 | None:
        return self._policies.get(organization_id)

    async def observe(self, policy_id: str) -> tuple[int, str, str]:
        for item in self._policies.values():
            if item.policy_id == policy_id:
                state = (
                    "REVOKED"
                    if item.revoked_at is not None or not item.active
                    else "STILL_ELIGIBLE"
                )
                return item.revision, item.checksum, state
        return 1, "sha256:" + "0" * 64, "UNVERIFIABLE"


__all__ = [
    "AccessPolicyFileV1",
    "FilePolicyCatalog",
    "OrganizationPolicyV1",
    "StoreAccessProfileV1",
    "StoreRolesV1",
]
