"""Shared authorization, visibility and profile resolution for the independent A/B searches."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime

from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    NotReady,
    ProfileMismatch,
    VisibilityMismatch,
)
from data_platform.layer3_storage.m02_vector_index.domain.search import (
    SearchGrant,
    authorize_search,
    effective_classifications,
)
from data_platform.layer3_storage.m02_vector_index.ports import (
    AuditEvent,
    AuditSink,
    CapabilityState,
    SearchReadRepository,
    SearchScope,
    StoredProfile,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    AuthorizationContextV1,
    CurrentVisibilityV1,
    PinnedManifestVisibilityV1,
    VectorSearchRequestV1,
)

_CURRENT_STATES: tuple[str, ...] = ("CURRENT",)
_PINNED_STATES: tuple[str, ...] = ("MATERIALIZED", "CURRENT", "HISTORICAL")


@dataclass(frozen=True, slots=True)
class ResolvedSearch:
    grant: SearchGrant
    profile: StoredProfile
    scope: SearchScope


class SearchContext:
    def __init__(
        self,
        repository: SearchReadRepository,
        capability: CapabilityState,
        audit: AuditSink,
        *,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self.repository = repository
        self.capability = capability
        self.audit = audit
        self.now = now or (lambda: datetime.now(UTC))

    def resolve(self, request: VectorSearchRequestV1, kind: str) -> ResolvedSearch:
        """Authorize before touching data; then pin visibility and profile exactly."""
        grant, states = self.authorize_visibility(
            request.organization_id, request.authorization, request.visibility
        )
        visibility = request.visibility
        profile = self.repository.get_profile(request.organization_id, request.profile_root)
        if profile is None or profile.kind != kind:
            raise ProfileMismatch()
        filters = request.filter
        scope = SearchScope(
            organization_id=request.organization_id,
            manifest_id=visibility.manifest_id,
            manifest_version=visibility.manifest_version,
            membership_states=states,
            profile_root=request.profile_root,
            limit=request.limit,
            classifications=effective_classifications(grant, filters.classifications),
            asset_ids=filters.asset_ids,
            document_ids=filters.document_ids,
            document_types=filters.document_types,
        )
        return ResolvedSearch(grant, profile, scope)

    def authorize_visibility(
        self,
        organization_id: str,
        authorization: AuthorizationContextV1,
        visibility: CurrentVisibilityV1 | PinnedManifestVisibilityV1,
    ) -> tuple[SearchGrant, tuple[str, ...]]:
        """Role/scope/pin authorization, then the exact CURRENT tuple or the pinned manifest."""
        if not self.capability.ready:
            raise NotReady()
        grant = authorize_search(
            roles=authorization.roles,
            data_scopes=authorization.data_scopes,
            purpose_code=authorization.purpose_code,
            scope_key=visibility.scope_key,
            pinned=visibility.mode == "PINNED_MANIFEST",
        )
        if visibility.mode == "CURRENT":
            projection = self.repository.get_projection(organization_id, visibility.scope_key)
            if (
                projection is None
                or projection.revoked_at is not None
                or (
                    projection.manifest_id,
                    projection.manifest_version,
                    projection.manifest_checksum,
                    projection.receipt_id,
                    projection.receipt_checksum,
                    projection.projection_version,
                )
                != (
                    visibility.manifest_id,
                    visibility.manifest_version,
                    visibility.manifest_checksum,
                    visibility.receipt_id,
                    visibility.receipt_checksum,
                    visibility.projection_version,
                )
            ):
                raise VisibilityMismatch()
            states = _CURRENT_STATES
        else:
            manifest = self.repository.get_manifest(
                organization_id, visibility.manifest_id, visibility.manifest_version
            )
            if (
                manifest is None
                or manifest.manifest_checksum != visibility.manifest_checksum
                or manifest.scope_key != visibility.scope_key
            ):
                raise VisibilityMismatch()
            states = _PINNED_STATES
        return grant, states

    def record(
        self,
        request: VectorSearchRequestV1,
        outcome: str,
        *,
        path: str,
        hits: int,
        eligible: int,
        fallback: bool = False,
    ) -> None:
        with suppress(Exception):  # audit failure never changes a search answer
            self.audit.append(
                AuditEvent(
                    "VECTOR_SEARCH",
                    request.organization_id,
                    request.correlation_id,
                    outcome,
                    self.now(),
                    (
                        ("mode", request.query.mode),
                        ("search_path", path),
                        ("visibility", request.visibility.mode),
                    ),
                    (("hits", hits), ("eligible", eligible), ("fallback", int(fallback))),
                )
            )


__all__ = ["ResolvedSearch", "SearchContext"]
