"""Resolve the identity a question names to one canonical entity, before planning.

The lookup is a public L3-M01 read (``LOOKUP_ENTITY``, or ``GET_ENTITY`` for an ``ent_…`` id)
under the request's own CURRENT bindings and server-derived store roles, so it only ever finds
entities the caller may read in the bound snapshots. Exactly one entity → the question is planned
with that anchor; none → an honest NO_MATCH; several → NEEDS_DISAMBIGUATION (the candidates are
not listed: a prefix that matches several customers must not enumerate them).

E-mail and phone lookups reveal who owns a contact detail, so they need the principal's PII
access; a name falls back from an exact to a prefix match only when the exact name is unknown.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Literal

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    AuthorizationContextV1,
    CuratedReadRequestV1,
    CurrentVisibilityV1,
)
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DependencyUnavailable,
    SnapshotUnavailable,
)

from .grant import RequestGrant
from .understanding import Identity

#: L3 entity type -> the M02 anchor kind of a planned question.
ANCHOR_KINDS = {"CUSTOMER": "CUSTOMER", "ORDER": "ORDER", "TICKET_COMPLAINT": "TICKET_COMPLAINT"}
_MAX_CANDIDATES = 10
_PII_KINDS = frozenset({"EMAIL", "PHONE"})


@dataclass(frozen=True, slots=True)
class Resolution:
    status: Literal["RESOLVED", "NOT_FOUND", "AMBIGUOUS"]
    entity_id: str | None = None
    anchor_kind: str | None = None
    candidate_count: int = 0
    scopes: tuple[str, ...] = field(default=())


def curated_request(
    grant: RequestGrant, scope: str, query: dict[str, Any], limit: int
) -> CuratedReadRequestV1:
    """A public L3-M01 read under the request's own CURRENT binding of ``scope`` and its roles."""
    binding = grant.bindings[scope]
    return CuratedReadRequestV1(
        organization_id=grant.context.organization_id,
        correlation_id=grant.correlation_id,
        authorization=AuthorizationContextV1(
            principal_id=grant.context.principal_id,
            roles=tuple(grant.store_roles.curated),
            data_scopes=(scope, "pii") if grant.store_roles.pii else (scope,),
            purpose_code=grant.store_purpose,
            policy_version=(
                f"{grant.context.policy_id}:{grant.context.policy_revision}:{grant.policy_checksum}"
            ),
        ),
        visibility=CurrentVisibilityV1(
            scope_key=scope,
            manifest_id=binding.manifest_id,
            manifest_version=binding.manifest_version,
            manifest_checksum=binding.manifest_checksum,
            receipt_id=binding.receipt_id,
            receipt_checksum=binding.receipt_checksum,
            projection_version=binding.store_projection_versions["L3-M01"],
        ),
        query=query,  # type: ignore[arg-type]
        limit=limit,
    )


class EntityResolver:
    def __init__(self, curated_read: Any) -> None:
        self._read = curated_read

    async def resolve(self, grant: RequestGrant, identity: Identity) -> Resolution:
        if identity.kind in _PII_KINDS and not grant.store_roles.pii:
            raise AccessDenied("contact-detail lookups need PII access")
        if not grant.store_roles.curated:
            raise AccessDenied("no curated-store role to resolve the identity")
        queries = self._queries(identity)
        for query in queries:  # NAME: exact first, prefix only when the exact name is unknown
            found = await self._across_scopes(grant, query)
            if found:
                return _resolution(found)
        return Resolution("NOT_FOUND")

    @staticmethod
    def _queries(identity: Identity) -> list[dict[str, Any]]:
        if identity.kind == "ENTITY_ID":
            return [{"query_kind": "GET_ENTITY", "entity_id": identity.value}]
        types = [item for item in identity.entity_types if item in ANCHOR_KINDS]
        base = {
            "query_kind": "LOOKUP_ENTITY",
            "key_kind": identity.kind,
            "value": identity.value,
            "entity_types": types,
        }
        if identity.kind == "NAME":
            return [{**base, "match": "EXACT"}, {**base, "match": "PREFIX"}]
        return [{**base, "match": "EXACT"}]

    async def _across_scopes(
        self, grant: RequestGrant, query: dict[str, Any]
    ) -> dict[str, tuple[str, set[str]]]:
        found: dict[str, tuple[str, set[str]]] = {}
        for scope, binding in sorted(grant.bindings.items()):
            projection = binding.store_projection_versions.get("L3-M01")
            if projection is None:
                continue  # this scope has no curated projection to resolve against
            request = curated_request(grant, scope, query, _MAX_CANDIDATES)
            try:
                response = await asyncio.to_thread(self._read.read, request)
            except PermissionError as error:
                raise AccessDenied("the curated store refused the identity lookup") from error
            except ValueError as error:
                if "VISIBILITY" in str(error):
                    raise SnapshotUnavailable("identity lookup saw another snapshot") from error
                raise DependencyUnavailable("identity lookup failed") from error
            except Exception as error:  # store/driver faults (e.g. index not migrated) stay safe
                raise DependencyUnavailable("identity lookup failed") from error
            if response.status != "OK":
                raise DependencyUnavailable("identity lookup was not served")
            for item in response.items:
                body = item.body
                entity_type = str(getattr(body, "entity_type", ""))
                if entity_type not in ANCHOR_KINDS:
                    continue
                entity_id = str(getattr(body, "entity_id", ""))
                found.setdefault(entity_id, (entity_type, set()))[1].add(scope)
        return found


def _resolution(found: dict[str, tuple[str, set[str]]]) -> Resolution:
    if len(found) > 1:
        return Resolution("AMBIGUOUS", candidate_count=len(found))
    entity_id, (entity_type, scopes) = next(iter(found.items()))
    return Resolution(
        "RESOLVED",
        entity_id=entity_id,
        anchor_kind=ANCHOR_KINDS[entity_type],
        candidate_count=1,
        scopes=tuple(sorted(scopes)),
    )


__all__ = ["ANCHOR_KINDS", "EntityResolver", "Resolution", "curated_request"]
