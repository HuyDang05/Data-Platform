"""Persistence protocols owned by the L3-M01 application boundary."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from data_platform.layer3_storage.m01_curated_store.domain.artifacts import CuratedArtifactVersion
from data_platform.layer3_storage.m01_curated_store.domain.integrity import (
    PageIdentity,
    PageReceipt,
)
from data_platform.layer3_storage.m01_curated_store.domain.membership import (
    CurrentScopeProjection,
    ManifestBinding,
    ObjectMembership,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadItemV1,
    CuratedReadRequestV1,
    CuratedWriteRequestV1,
)


@dataclass(frozen=True, slots=True)
class PageCommitResult:
    inserted_count: int
    unchanged_count: int


@dataclass(frozen=True, slots=True)
class ReadPage:
    items: tuple[CuratedReadItemV1, ...]
    next_cursor: str | None = None


class CuratedWriteRepository(Protocol):
    def get_page(self, identity: PageIdentity) -> PageReceipt | None: ...

    def get_artifact(
        self, organization_id: str, artifact_id: str, artifact_version: int
    ) -> CuratedArtifactVersion | None: ...

    def commit_page(
        self,
        artifact: CuratedArtifactVersion,
        receipt: PageReceipt,
        request: CuratedWriteRequestV1,
        *,
        artifact_exists: bool | None = None,
        before_commit: Callable[[PageCommitResult], None] | None = None,
    ) -> PageCommitResult: ...


class VisibilityRepository(Protocol):
    def get_projection(
        self, organization_id: str, scope_key: str
    ) -> CurrentScopeProjection | None: ...

    def get_manifest(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> ManifestBinding | None: ...

    def is_manifest_verified(
        self, organization_id: str, manifest_id: str, manifest_version: int
    ) -> bool: ...

    def list_memberships(
        self, organization_id: str, scope_key: str
    ) -> tuple[ObjectMembership, ...]: ...

    def apply_projection(
        self,
        projection: CurrentScopeProjection,
        memberships: tuple[ObjectMembership, ...],
        *,
        command_id: str,
        command_checksum: str,
    ) -> None: ...

    def get_command_result(self, command_id: str, command_checksum: str) -> object | None: ...


class CuratedReadRepository(Protocol):
    def read(self, request: CuratedReadRequestV1) -> ReadPage: ...


__all__ = [
    "CuratedReadRepository",
    "CuratedWriteRepository",
    "PageCommitResult",
    "ReadPage",
    "VisibilityRepository",
]
