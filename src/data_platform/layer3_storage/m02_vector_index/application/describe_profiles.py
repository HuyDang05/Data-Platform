"""Authorized serving-profile catalog of one visible manifest (metadata only, no vectors)."""

from __future__ import annotations

from typing import Literal, cast

from data_platform.layer3_storage.m02_vector_index.application.search_common import SearchContext
from data_platform.layer3_storage.m02_vector_index.domain.errors import (
    SEARCH_ERROR_CODES,
    safe_code,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.profiles import (
    ProfileErrorCode,
    ServingProfilesErrorV1,
    ServingProfilesRequestV1,
    ServingProfilesResultV1,
    ServingProfileV1,
)

_PROFILE_ERRORS = frozenset(
    {
        "L3-M02-FORBIDDEN",
        "L3-M02-TENANT-MISMATCH",
        "L3-M02-VISIBILITY-MISMATCH",
        "L3-M02-NOT-READY",
        "L3-M02-RETRYABLE-STORE",
    }
)


class DescribeServingProfiles:
    def __init__(self, context: SearchContext) -> None:
        self._context = context

    def execute(self, request: ServingProfilesRequestV1) -> ServingProfilesResultV1:
        visibility = request.visibility
        try:
            _, states = self._context.authorize_visibility(
                request.organization_id, request.authorization, visibility
            )
            found = self._context.repository.serving_profiles(
                request.organization_id,
                visibility.manifest_id,
                visibility.manifest_version,
                states,
            )
            profiles = tuple(
                ServingProfileV1(
                    kind=cast(Literal["LEXICAL", "DENSE"], profile.kind),
                    profile_root=profile.profile_root,
                    profile_id=profile.profile_id,
                    profile_checksum=profile.profile_checksum,
                    dimension=(
                        profile.lexical.dimension
                        if profile.lexical is not None
                        else profile.dense.dimension  # type: ignore[union-attr]
                    ),
                    vector_count=count,
                    analyzer_root=None
                    if profile.lexical is None
                    else profile.lexical.analyzer_root,
                    vocabulary_root=(
                        None if profile.lexical is None else profile.lexical.vocabulary_root
                    ),
                    model_id=profile.model_id if profile.kind == "DENSE" else None,
                    model_revision=profile.model_revision if profile.kind == "DENSE" else None,
                    preprocessing_root=(
                        profile.preprocessing_root if profile.kind == "DENSE" else None
                    ),
                )
                for profile, count in found
            )
            return ServingProfilesResultV1(
                organization_id=request.organization_id,
                correlation_id=request.correlation_id,
                status="OK",
                scope_key=visibility.scope_key,
                manifest_id=visibility.manifest_id,
                manifest_version=visibility.manifest_version,
                profiles=profiles,
            )
        except Exception as error:
            code = safe_code(error, SEARCH_ERROR_CODES)
            if code not in _PROFILE_ERRORS:
                code = "L3-M02-RETRYABLE-STORE"
            status: Literal["DENIED", "NOT_READY", "FAILED"] = (
                "NOT_READY"
                if code == "L3-M02-NOT-READY"
                else "FAILED"
                if code == "L3-M02-RETRYABLE-STORE"
                else "DENIED"
            )
            return ServingProfilesResultV1(
                organization_id=request.organization_id,
                correlation_id=request.correlation_id,
                status=status,
                scope_key=visibility.scope_key,
                manifest_id=visibility.manifest_id,
                manifest_version=visibility.manifest_version,
                error=ServingProfilesErrorV1(
                    code=cast(ProfileErrorCode, code),
                    retryable=code == "L3-M02-RETRYABLE-STORE",
                    safe_message="serving profiles unavailable",
                ),
            )


__all__ = ["DescribeServingProfiles"]
