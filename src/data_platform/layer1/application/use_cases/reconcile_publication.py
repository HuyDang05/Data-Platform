"""Compare desired catalog projection with the external entity. No reverse write."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.external_catalog import CatalogEntity, ExternalCatalog
from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.catalog_errors import field_diff_names
from data_platform.layer1.domain.catalog_projection import (
    build_projection,
    map_sql_catalog_body,
    mapping_key_for_asset_type,
    p1_catalog_mapping_supported,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata
from data_platform.layer1.domain.publication import Publication
from data_platform.layer1.domain.publication_eligibility import trust_state_from_annotations
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock

_GOVERNED_ANNOTATION_TYPES = frozenset(
    {"GLOSSARY", "GLOSSARY_TERM", "PII", "SENSITIVITY", "SECURITY"}
)


class ReconciliationOutcome(StrEnum):
    IN_SYNC = "IN_SYNC"
    INTERNAL_NEWER = "INTERNAL_NEWER"
    EXTERNAL_MISSING = "EXTERNAL_MISSING"
    DRIFT_DETECTED = "DRIFT_DETECTED"
    ETAG_CONFLICT = "ETAG_CONFLICT"
    EXTERNAL_UNREACHABLE = "EXTERNAL_UNREACHABLE"
    MAPPING_INCOMPATIBLE = "MAPPING_INCOMPATIBLE"


class _CatalogMapping(Protocol):
    def is_supported(self, asset_type: str) -> bool: ...

    def mapping_version(self) -> str: ...


class _ReconcilePolicy(Protocol):
    bidirectional_fields: tuple[str, ...]


def classify_catalog_reconciliation(
    *,
    desired_body: Mapping[str, object],
    desired_version: int,
    stored_etag: str | None,
    seen: CatalogEntity | None,
    unreachable: bool,
    mapping_supported: bool,
) -> ReconciliationOutcome:
    if not mapping_supported:
        return ReconciliationOutcome.MAPPING_INCOMPATIBLE
    if unreachable:
        return ReconciliationOutcome.EXTERNAL_UNREACHABLE
    if seen is None:
        return ReconciliationOutcome.EXTERNAL_MISSING
    fields = field_diff_names(desired_body, seen.body)
    try:
        external_version = int(seen.external_version)
    except ValueError:
        external_version = 0
    etag_mismatch = stored_etag is not None and stored_etag != seen.etag
    if fields:
        return ReconciliationOutcome.DRIFT_DETECTED
    if etag_mismatch:
        return ReconciliationOutcome.ETAG_CONFLICT
    if desired_version > external_version:
        return ReconciliationOutcome.INTERNAL_NEWER
    return ReconciliationOutcome.IN_SYNC


@dataclass(frozen=True, slots=True)
class ReconcilePublicationResult:
    outcome: ReconciliationOutcome
    internal_version: int
    external_version: str | None
    field_diff: tuple[str, ...]
    publication: Publication


class ReconcilePublication:
    def __init__(
        self,
        repository: CatalogRepository,
        catalog: ExternalCatalog,
        mapping: _CatalogMapping,
        policy: _ReconcilePolicy,
        clock: Clock,
    ) -> None:
        self._repository = repository
        self._catalog = catalog
        self._mapping = mapping
        self._policy = policy
        self._clock = clock

    def execute(self, publication_id: UUID, context: AccessContext) -> ReconcilePublicationResult:
        now = self._clock.now()
        _ = self._policy.bidirectional_fields
        with self._repository.transaction() as unit:
            publication = unit.get_publication(context.tenant_id, publication_id)
            if publication is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Publication was not found",
                )
            asset = unit.get_asset(context.tenant_id, publication.asset_id)
            version = unit.load_asset_version_number(
                context.tenant_id, publication.asset_id, publication.asset_version
            )
            if asset is None or version is None:
                raise PublicationContractError(
                    Layer1V7ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Asset version was not found",
                )
            annotations_before = tuple(
                dict(item)
                for item in unit.list_verified_annotations(
                    context.tenant_id, publication.asset_id, publication.asset_version
                )
            )
            mapping_type = mapping_key_for_asset_type(asset.asset_type.value)
            metadata = version.canonical_metadata
            mapping_ok = (
                self._mapping.is_supported(mapping_type)
                and p1_catalog_mapping_supported(mapping_type)
                and isinstance(metadata, CanonicalMetadata)
            )
            desired_body: dict[str, object] = {}
            catalog_fqn = publication.catalog_ref
            if mapping_ok and isinstance(metadata, CanonicalMetadata):
                identity = metadata.identity
                desired_body = map_sql_catalog_body(
                    metadata=metadata,
                    display_name=asset.display_name,
                    owner=next(
                        (
                            str(item.get("verified_value"))
                            for item in annotations_before
                            if str(item.get("annotation_type") or "").upper() == "OWNER"
                            and item.get("verified_value")
                        ),
                        None,
                    ),
                    domain=next(
                        (
                            str(item.get("verified_value"))
                            for item in annotations_before
                            if str(item.get("annotation_type") or "").upper() == "DOMAIN"
                            and item.get("verified_value")
                        ),
                        None,
                    ),
                    glossary_terms=tuple(
                        str(item.get("verified_value") or item.get("controlled_ref"))
                        for item in annotations_before
                        if str(item.get("annotation_type") or "").upper()
                        in {"GLOSSARY", "GLOSSARY_TERM"}
                        and (item.get("verified_value") or item.get("controlled_ref"))
                    ),
                    tags=tuple(
                        str(item.get("verified_value"))
                        for item in annotations_before
                        if str(item.get("annotation_type") or "").upper() in {"TAG", "PII"}
                        and item.get("verified_value")
                    ),
                    trust_state=trust_state_from_annotations(annotations_before),
                )
                projection = build_projection(
                    tenant_id=context.tenant_id,
                    asset_id=asset.id,
                    asset_version=publication.asset_version,
                    source_id=asset.source_id,
                    schema_name=identity.schema_name,
                    object_name=identity.object_name,
                    asset_type=mapping_type,
                    mapping_version=self._mapping.mapping_version(),
                    body=desired_body,
                    desired_catalog_version=publication.desired_catalog_version,
                )
                catalog_fqn = projection.catalog_fqn
            stored = (
                unit.get_catalog_reference_by_fqn(context.tenant_id, catalog_fqn)
                if catalog_fqn
                else None
            )
            stored_etag = publication.etag
            if stored_etag is None and stored is not None:
                raw = stored.get("etag")
                stored_etag = str(raw) if raw else None
            unreachable = False
            seen: CatalogEntity | None = None
            if catalog_fqn:
                try:
                    seen = self._catalog.get_by_fqn(context.tenant_id, catalog_fqn)
                except PublicationContractError as error:
                    if str(error.code) == Layer1V7ErrorCode.CATALOG_UNAVAILABLE.value:
                        unreachable = True
                    else:
                        raise
            outcome = classify_catalog_reconciliation(
                desired_body=desired_body,
                desired_version=publication.desired_catalog_version,
                stored_etag=stored_etag,
                seen=seen,
                unreachable=unreachable,
                mapping_supported=mapping_ok,
            )
            fields = (
                field_diff_names(desired_body, seen.body)
                if seen is not None
                else ()
            )
            unit.persist_reconciliation_report(
                tenant_id=context.tenant_id,
                publication_id=publication.id,
                result=outcome.value,
                internal_version=publication.desired_catalog_version,
                external_version=None if seen is None else seen.external_version,
                etag_stored=stored_etag,
                etag_seen=None if seen is None else seen.etag,
                field_diff={"fields": list(fields)},
                created_at=now,
            )
            annotations_after = tuple(
                dict(item)
                for item in unit.list_verified_annotations(
                    context.tenant_id, publication.asset_id, publication.asset_version
                )
            )
            _assert_governed_annotations_unchanged(annotations_before, annotations_after)
            return ReconcilePublicationResult(
                outcome=outcome,
                internal_version=publication.desired_catalog_version,
                external_version=None if seen is None else seen.external_version,
                field_diff=fields,
                publication=publication,
            )


def _assert_governed_annotations_unchanged(
    before: Sequence[Mapping[str, object]],
    after: Sequence[Mapping[str, object]],
) -> None:
    def _governed(rows: Sequence[Mapping[str, object]]) -> tuple[tuple[str, str], ...]:
        items: list[tuple[str, str]] = []
        for item in rows:
            kind = str(item.get("annotation_type") or "").upper()
            if kind in _GOVERNED_ANNOTATION_TYPES:
                items.append((kind, str(item.get("verified_value") or "")))
        return tuple(items)

    if _governed(before) != _governed(after):
        raise PublicationContractError(
            Layer1V7ErrorCode.CATALOG_PAYLOAD_INVALID,
            "Reconciliation must not write external edits into governed annotations",
        )
