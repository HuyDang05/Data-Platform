"""Public Layer 2 readers → bounded M01 curated pages for one exact M04 route.

Only versioned public contracts are used: M04 ``NormalizationBatchReaderV2`` (sealed outputs and
M04-owned classification bindings), M05 ``EntityResolutionBatchReaderV2`` and M06
``SemanticArtifactLookupV1``. Pages are deterministic for a given route, so replays converge.

Row keys are scoped by the owning artifact: the same owner object re-published in another batch
becomes a separate curated row instead of a checksum conflict.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from hashlib import sha256
from typing import Any, Protocol, cast
from uuid import UUID

from data_platform.layer2_processing.m04_cleaning_normalization.public.v1.outputs import (
    NormalizedArtifactV1,
    NormalizedRecordV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    CuratedOutputBindingV2,
    FieldClassificationBindingV2,
    NormalizationBatchReaderV2,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2.reader import (
    NormalizationBatchReadRequestV2,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchPageV2,
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    RelationshipClaimV1,
    SemanticArtifactLookupRequestV1,
    SemanticArtifactLookupV1,
)
from data_platform.layer3_storage.m01_curated_store.domain.classification import (
    DERIVED_ITEM_BINDING,
    DERIVED_ITEM_LEVEL,
    strictest,
)
from data_platform.layer3_storage.m01_curated_store.ports.route_sources import (
    CuratedPageDraft,
    CuratedSourceError,
    CuratedSourceUnavailable,
)
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CanonicalEntityV1,
    ClassificationV1,
    CuratedRecordV1,
    DocumentElementV1,
    EmptyFieldV1,
    EntityMemberV1,
    EntityRelationV1,
    NonValueFieldV1,
    NormalizedValueV1,
    SemanticFactV1,
    ValidFieldV1,
)
from data_platform.layer3_storage.m01_curated_store.public.v1.write import (
    CuratedItemV1,
    MemberOutputRefV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import MaterializationRouteV1

PAGE_LIMIT = 500
#: M05 V2 publishes accepted memberships/relations without a numeric score.
M05_ACCEPTED_CONFIDENCE_BP = 10_000


class EntityBatchReader(Protocol):
    def read_page(
        self, request: EntityResolutionBatchReadRequestV2
    ) -> EntityResolutionBatchPageV2: ...


def _value(value: Any) -> NormalizedValueV1:
    return NormalizedValueV1(
        kind=str(getattr(value.kind, "value", value.kind)),  # type: ignore[arg-type]
        value=value.value,
        currency=value.currency,
        unit=value.unit,
        items=None if value.items is None else tuple(_value(item) for item in value.items),
        entries=None
        if value.entries is None
        else {key: _value(item) for key, item in value.entries},
    )


def _field(field: Any, binding: FieldClassificationBindingV2) -> Any:
    classification = ClassificationV1(
        level=binding.classification, binding_ref=binding.classification_binding_ref.object_id
    )
    evidence = tuple(dict.fromkeys(ref.object_id for ref in binding.evidence_refs))
    state = str(getattr(field.state, "value", field.state))
    common = {
        "classification": classification,
        "evidence_reference_ids": evidence,
        "field_checksum": field.field_checksum,
    }
    if state == "VALID":
        return ValidFieldV1(value=_value(field.value), **common)
    if state == "EMPTY":
        subtype = str(getattr(field.empty_subtype, "value", field.empty_subtype))
        return EmptyFieldV1(empty_subtype=subtype, **common)  # type: ignore[arg-type]
    return NonValueFieldV1(state=state, **common)  # type: ignore[arg-type]


def _classification(binding: CuratedOutputBindingV2) -> ClassificationV1:
    if not binding.field_classifications:
        raise CuratedSourceError("L3-M01-CLASSIFICATION-GAP")
    level = strictest(tuple(item.classification for item in binding.field_classifications))
    chosen = next(item for item in binding.field_classifications if item.classification == level)
    return ClassificationV1(level=level, binding_ref=chosen.classification_binding_ref.object_id)  # type: ignore[arg-type]


def _derived() -> ClassificationV1:
    return ClassificationV1(level=DERIVED_ITEM_LEVEL, binding_ref=DERIVED_ITEM_BINDING)  # type: ignore[arg-type]


def _plain_text(element: Any) -> str:
    for item in element.fields:
        if item.canonical_path == "/text" and item.value is not None:
            if str(getattr(item.value.kind, "value", item.value.kind)) in {"ARRAY", "OBJECT"}:
                return ""
            text = item.value.value
            return text if isinstance(text, str) else ""
    return ""


def _checksum(*parts: object) -> str:
    return sha256(":".join(str(part) for part in parts).encode()).hexdigest()


class Layer2CuratedPageSource:
    def __init__(
        self,
        *,
        normalized: NormalizationBatchReaderV2 | None = None,
        entities: EntityBatchReader | None = None,
        semantics: SemanticArtifactLookupV1 | None = None,
        page_size: int = PAGE_LIMIT,
    ) -> None:
        if not 1 <= page_size <= PAGE_LIMIT:
            raise ValueError("invalid curated page size")
        self._normalized = normalized
        self._entities = entities
        self._semantics = semantics
        self._page_size = page_size

    def pages(self, route: MaterializationRouteV1) -> Iterator[CuratedPageDraft]:
        if route.group_kind in {"NORMALIZED_RECORDS", "NORMALIZED_TEXT"}:
            yield from self._normalized_pages(route)
        elif route.group_kind == "ENTITY_RESOLUTION":
            yield from self._entity_pages(route)
        elif route.group_kind == "SEMANTIC_ARTIFACTS":
            yield from self._semantic_pages(route)
        else:
            raise CuratedSourceError("L3-M01-SCHEMA-CONFLICT")

    # -- shared paging -------------------------------------------------------------------
    def _chunks(
        self, source_page: int, source_checksum: str, items: Sequence[CuratedItemV1], skipped: int
    ) -> Iterator[tuple[str, str, tuple[CuratedItemV1, ...], int]]:
        if not items:
            yield f"{source_page:06d}.000", _checksum(source_checksum, 0), (), skipped
            return
        for index, start in enumerate(range(0, len(items), self._page_size)):
            chunk = tuple(items[start : start + self._page_size])
            yield (
                f"{source_page:06d}.{index:03d}",
                _checksum(source_checksum, index),
                chunk,
                skipped if index == 0 else 0,
            )

    # -- M04 -----------------------------------------------------------------------------
    def _normalized_pages(self, route: MaterializationRouteV1) -> Iterator[CuratedPageDraft]:
        if self._normalized is None:
            raise CuratedSourceUnavailable("L3-M01-M04-READER-NOT-CONFIGURED")
        try:
            batch_id = UUID(route.artifact_id)
        except ValueError as error:
            raise CuratedSourceError("L3-M01-SCHEMA-CONFLICT") from error
        cursor: str | None = None
        number = 0
        while True:
            page = self._normalized.read_page(
                NormalizationBatchReadRequestV2(
                    organization_id=route.organization_id,
                    consumer_module="L3-M01",
                    batch_id=batch_id,
                    batch_version=route.artifact_version,
                    root_checksum=route.artifact_checksum,
                    cursor=cursor,
                    page_size=self._page_size,
                )
            )
            if page.organization_id != route.organization_id:
                raise CuratedSourceError("L3-M01-TENANT-MISMATCH")
            if page.root_checksum != route.artifact_checksum:
                raise CuratedSourceError("L3-M01-INTEGRITY-CONFLICT")
            bindings = {item.output_id: item for item in page.curated_bindings}
            items: list[CuratedItemV1] = []
            skipped = 0
            for output in page.outputs:
                binding = bindings.get(output.output_id)
                if binding is None or binding.output_checksum != output.output_checksum:
                    raise CuratedSourceError("L3-M01-CLASSIFICATION-GAP")
                if route.group_kind == "NORMALIZED_RECORDS":
                    if not isinstance(output, NormalizedRecordV1):
                        raise CuratedSourceError("L3-M01-SCHEMA-CONFLICT")
                    if output.rejected:
                        skipped += 1  # M04-rejected records are never curated business rows
                        continue
                    items.append(self._record(route, output, binding))
                else:
                    if not isinstance(output, NormalizedArtifactV1):
                        raise CuratedSourceError("L3-M01-SCHEMA-CONFLICT")
                    items.extend(self._elements(route, output, binding))
            for page_key, checksum, chunk, chunk_skipped in self._chunks(
                page.page_number, page.page_checksum, items, skipped
            ):
                number += 1
                yield CuratedPageDraft(page_key, number, checksum, chunk, chunk_skipped)
            cursor = page.next_cursor
            if cursor is None:
                return

    @staticmethod
    def _record(
        route: MaterializationRouteV1, output: NormalizedRecordV1, binding: CuratedOutputBindingV2
    ) -> CuratedRecordV1:
        by_path = {item.canonical_path: item for item in binding.field_classifications}
        fields: dict[str, Any] = {}
        for field in output.fields:
            classification = by_path.get(field.canonical_path)
            if classification is None:
                raise CuratedSourceError("L3-M01-CLASSIFICATION-GAP")
            fields.setdefault(field.canonical_path, _field(field, classification))
        evidence = tuple(
            sorted({ref for value in fields.values() for ref in value.evidence_reference_ids})
        )
        return CuratedRecordV1(
            row_key=f"{route.artifact_id}:{output.output_id}",
            item_version=output.output_version,
            item_checksum=output.output_checksum,
            classification=_classification(binding),
            evidence_reference_ids=evidence,
            source_reference_ids=(binding.source_asset_id,),
            source_asset_id=binding.source_asset_id,
            collection=binding.source_asset_id,
            source_record_reference=output.source_record_id,
            fields=fields,
        )

    @staticmethod
    def _elements(
        route: MaterializationRouteV1,
        output: NormalizedArtifactV1,
        binding: CuratedOutputBindingV2,
    ) -> list[CuratedItemV1]:
        classification = _classification(binding)
        locators = {item.document_element_id: item for item in binding.document_locators}
        heading: tuple[str, ...] = ()
        items: list[CuratedItemV1] = []
        for element in sorted(output.elements, key=lambda item: item.reading_order):
            locator = locators.get(element.document_element_id)
            if locator is None:
                raise CuratedSourceError("L3-M01-REFERENCE-GAP")
            text = _plain_text(element)
            role = str(getattr(element.element_kind, "value", element.element_kind))
            if role == "HEADING" and text.strip():
                heading = (text.strip()[:256],)
            element_id = str(element.document_element_id)
            locator_id = locator.citation_locator_ref.object_id
            items.append(
                DocumentElementV1(
                    row_key=f"{route.artifact_id}:{output.output_id}:{element_id}",
                    item_version=output.output_version,
                    item_checksum=element.element_checksum,
                    classification=classification,
                    evidence_reference_ids=tuple(sorted({element_id, locator_id})),
                    source_reference_ids=(binding.source_asset_id,),
                    source_asset_id=binding.source_asset_id,
                    document_id=output.document_version_id,
                    element_id=element_id,
                    parent_element_id=(
                        None
                        if element.parent_element_id is None
                        else str(element.parent_element_id)
                    ),
                    reading_order=element.reading_order,
                    role=role,
                    heading_path=heading,
                    text=text,
                    text_checksum=sha256(text.encode("utf-8")).hexdigest(),
                    citation_locator={
                        "citation_locator_id": locator_id,
                        "document_version_id": output.document_version_id,
                        "reading_order": element.reading_order,
                    },
                )
            )
        return items

    # -- M05 -----------------------------------------------------------------------------
    def _entity_pages(self, route: MaterializationRouteV1) -> Iterator[CuratedPageDraft]:
        if self._entities is None:
            raise CuratedSourceUnavailable("L3-M01-M05-READER-NOT-CONFIGURED")
        sources = tuple(route.source_reference_ids)
        if not sources:
            raise CuratedSourceError("L3-M01-REFERENCE-GAP")
        try:
            batch_id = UUID(route.artifact_id)
        except ValueError as error:
            raise CuratedSourceError("L3-M01-SCHEMA-CONFLICT") from error
        request = EntityResolutionBatchReadRequestV2(
            organization_id=route.organization_id,
            consumer_module="L3-M01",
            batch_id=batch_id,
            batch_version=route.artifact_version,
            root_checksum=route.artifact_checksum,
            page_size=self._page_size,
        )
        cursor: str | None = None
        number = source_page = 0
        seen_relations: set[str] = set()
        while True:
            page = self._entities.read_page(request.model_copy(update={"cursor": cursor}))
            source_page += 1
            if page.organization_id != route.organization_id:
                raise CuratedSourceError("L3-M01-TENANT-MISMATCH")
            if page.root_checksum != route.artifact_checksum:
                raise CuratedSourceError("L3-M01-INTEGRITY-CONFLICT")
            items: list[CuratedItemV1] = []
            for snapshot in page.snapshots:
                evidence = tuple(
                    sorted(
                        {item.member.normalized_output.object_id for item in snapshot.memberships}
                    )
                )
                items.append(
                    CanonicalEntityV1(
                        row_key=f"{route.artifact_id}:entity:{snapshot.snapshot_id}",
                        item_version=snapshot.snapshot_version,
                        item_checksum=snapshot.snapshot_checksum,
                        classification=_derived(),
                        evidence_reference_ids=evidence,
                        source_reference_ids=sources,
                        entity_id=snapshot.entity_id,
                        entity_type=str(snapshot.entity_type.value),  # type: ignore[arg-type]
                        entity_version=snapshot.snapshot_version,
                        snapshot_id=snapshot.snapshot_id,
                        snapshot_checksum=snapshot.snapshot_checksum,
                        predecessor_snapshot_id=snapshot.predecessor_snapshot_id,
                    )
                )
            for membership in page.memberships:
                member = membership.member
                items.append(
                    EntityMemberV1(
                        row_key=(
                            f"{route.artifact_id}:membership:"
                            f"{membership.snapshot_id}:{member.member_version_id}"
                        ),
                        item_version=1,
                        item_checksum=membership.membership_checksum,
                        classification=_derived(),
                        evidence_reference_ids=(member.normalized_output.object_id,),
                        source_reference_ids=sources,
                        entity_id=membership.entity_id,
                        member_id=member.logical_member_id,
                        member_version_id=member.member_version_id,
                        normalized_output_reference=member.normalized_output.object_id,
                        decision_id=membership.decision_id,
                        membership_state=membership.state,
                        confidence_bp=M05_ACCEPTED_CONFIDENCE_BP,
                    )
                )
            for relation in page.relations:
                if relation.relation_id in seen_relations:
                    continue
                seen_relations.add(relation.relation_id)
                items.append(
                    EntityRelationV1(
                        row_key=f"{route.artifact_id}:relation:{relation.relation_id}",
                        item_version=1,
                        item_checksum=relation.relation_checksum,
                        classification=_derived(),
                        evidence_reference_ids=(relation.relation_id,),
                        source_reference_ids=sources,
                        relation_id=relation.relation_id,
                        subject_id=relation.source_entity_id,
                        predicate=str(relation.relation_type.value),
                        object_id=relation.target_entity_id,
                        confidence_bp=M05_ACCEPTED_CONFIDENCE_BP,
                    )
                )
            outputs = {
                (item.member.member_version_id, item.entity_id): item.member
                for item in page.memberships
            }
            for page_key, checksum, chunk, chunk_skipped in self._chunks(
                source_page, page.page_checksum, items, 0
            ):
                number += 1
                yield CuratedPageDraft(
                    page_key,
                    number,
                    checksum,
                    chunk,
                    chunk_skipped,
                    member_output_refs=_member_output_refs(chunk, outputs),
                )
            cursor = page.next_cursor
            if cursor is None:
                return

    # -- M06 -----------------------------------------------------------------------------
    def _semantic_pages(self, route: MaterializationRouteV1) -> Iterator[CuratedPageDraft]:
        if self._semantics is None:
            raise CuratedSourceUnavailable("L3-M01-M06-READER-NOT-CONFIGURED")
        if not route.source_reference_ids:
            raise CuratedSourceError("L3-M01-REFERENCE-GAP")
        response = self._semantics.lookup_artifact(
            SemanticArtifactLookupRequestV1(
                organization_id=route.organization_id,
                consumer_module="L3-M01",
                artifact_id=route.artifact_id,
                checksum=route.artifact_checksum,
            )
        )
        artifact = response.artifact
        value: Any = None
        if artifact.payload is not None and not is_m05_relation_projection(artifact):
            payloads = self._semantics.read_payloads(
                route.organization_id, (artifact.payload.payload_checksum,)
            )
            value = payloads.get(artifact.payload.payload_checksum)
        yield semantic_draft(route, artifact, value)

    def semantic_bundle(
        self, routes: Sequence[MaterializationRouteV1]
    ) -> dict[str, CuratedPageDraft | CuratedSourceError | CuratedSourceUnavailable]:
        """The single-page semantic drafts of many routes with two bulk Layer 2 reads.

        Every route gets its own outcome (a draft or the exact error the single path raises),
        so one bad artifact never fails the others.
        """
        outcome: dict[str, CuratedPageDraft | CuratedSourceError | CuratedSourceUnavailable] = {}
        if self._semantics is None or not hasattr(self._semantics, "lookup_artifacts"):
            for route in routes:
                outcome[route.route_id] = CuratedSourceUnavailable(
                    "L3-M01-M06-READER-NOT-CONFIGURED"
                )
            return outcome
        by_org: dict[str, list[MaterializationRouteV1]] = {}
        for route in routes:
            by_org.setdefault(route.organization_id, []).append(route)
        for organization_id, owned in by_org.items():
            found = self._semantics.lookup_artifacts(
                organization_id,
                [
                    SemanticArtifactLookupRequestV1(
                        organization_id=organization_id,
                        consumer_module="L3-M01",
                        artifact_id=route.artifact_id,
                        checksum=route.artifact_checksum,
                    )
                    for route in owned
                ],
            )
            wanted = {
                value.artifact.payload.payload_checksum
                for value in found.values()
                if not isinstance(value, str)
                and value.artifact.payload is not None
                and not is_m05_relation_projection(value.artifact)
            }
            payloads = (
                self._semantics.read_payloads(organization_id, tuple(sorted(wanted)))
                if wanted
                else {}
            )
            for route in owned:
                value = found.get(route.artifact_id)
                if not route.source_reference_ids:
                    outcome[route.route_id] = CuratedSourceError("L3-M01-REFERENCE-GAP")
                elif value is None or isinstance(value, str):
                    outcome[route.route_id] = CuratedSourceError("L3-M01-SOURCE-INVALID")
                else:
                    artifact = value.artifact
                    payload = (
                        None
                        if artifact.payload is None
                        else payloads.get(artifact.payload.payload_checksum)
                    )
                    try:
                        outcome[route.route_id] = semantic_draft(route, artifact, payload)
                    except CuratedSourceError as error:
                        outcome[route.route_id] = error
        return outcome


def semantic_draft(route: MaterializationRouteV1, artifact: Any, value: Any) -> CuratedPageDraft:
    """The one page an exact L2-M06 artifact contributes (shared by both paths)."""
    if (
        artifact.organization_id != route.organization_id
        or artifact.version != route.artifact_version
    ):
        raise CuratedSourceError("L3-M01-INTEGRITY-CONFLICT")
    if is_m05_relation_projection(artifact):
        # The relation itself is already curated by the ENTITY_RESOLUTION route (M01
        # EntityRelationV1) and materialized in the L3-M03 graph; the claim adds no fact.
        return CuratedPageDraft(
            "000001.000", 1, _checksum(artifact.artifact_checksum, 0), (), skipped_items=1
        )
    processors = processor_basis(artifact, value)
    if not processors:
        raise CuratedSourceError("L3-M01-PROCESSOR-BASIS-MISSING")
    subjects = [artifact.subject.reference.object_id]
    if isinstance(artifact, RelationshipClaimV1):
        subjects.append(artifact.object_subject.reference.object_id)
    receipt = artifact.disposition.applied_review_receipt
    fact = SemanticFactV1(
        row_key=f"{route.artifact_id}:fact",
        item_version=artifact.version,
        item_checksum=artifact.artifact_checksum,
        classification=_derived(),
        evidence_reference_ids=tuple(
            sorted({item.evidence.object_id for item in artifact.evidence})
        ),
        source_reference_ids=tuple(route.source_reference_ids),
        fact_id=artifact.artifact_id,
        fact_key=artifact.semantic_key,
        value=value,
        subject_ids=tuple(dict.fromkeys(subjects)),
        processors=cast(Any, processors),
        confidence_bp=artifact.confidence.decision_score_bp,
        acceptance_basis="HUMAN_REVIEWED" if receipt is not None else "MACHINE",
        review_receipt_reference=None if receipt is None else receipt.object_id,
    )
    return CuratedPageDraft("000001.000", 1, _checksum(artifact.artifact_checksum, 0), (fact,))


def _member_output_refs(
    chunk: tuple[CuratedItemV1, ...], outputs: dict[tuple[str, str], Any]
) -> tuple[MemberOutputRefV1, ...]:
    refs: list[MemberOutputRefV1] = []
    for item in chunk:
        if not isinstance(item, EntityMemberV1):
            continue
        member = outputs.get((item.member_version_id, item.entity_id))
        if member is None:
            continue
        refs.append(
            MemberOutputRefV1(
                member_version_id=item.member_version_id,
                entity_id=item.entity_id,
                entity_type=str(member.entity_type.value),  # type: ignore[arg-type]
                output_checksum=member.normalized_output.checksum,
            )
        )
    return tuple(refs)


_PROCESSOR_KINDS = ("RULE", "MODEL")


def is_m05_relation_projection(artifact: Any) -> bool:
    """A relationship claim that only re-states an exact L2-M05 relation (no new knowledge).

    Claims M06 derives on its own (no upstream M05 relation, e.g. a document policy reference)
    are still curated.
    """
    upstream = getattr(artifact, "upstream_relation", None)
    return (
        isinstance(artifact, RelationshipClaimV1)
        and upstream is not None
        and upstream.owner == "L2-M05"
    )


def processor_basis(artifact: Any, payload_value: Any) -> tuple[str, ...]:
    """Which L2-M06 processors produced an artifact, from the strongest evidence available.

    1. the contract's ``processors`` (exact ``ProcessorBasisV1`` entries);
    2. the ``processors`` list L2-M06 records inside the payload of model-assisted artifacts;
    3. ``RULE`` when no model profile is pinned in the policy binding: L2-M06 pins the model
       ``profile_digest`` whenever a model took part, so an unpinned artifact is rule-only.
    Anything else (a model profile pinned but no explicit list) stays unknown: ``()``.
    """
    declared = tuple(dict.fromkeys(item.processor_kind for item in artifact.processors))
    if declared:
        return declared
    if isinstance(payload_value, dict):
        listed = payload_value.get("processors")
        if isinstance(listed, list | tuple) and listed:
            kinds = tuple(dict.fromkeys(str(item) for item in listed))
            return kinds if all(kind in _PROCESSOR_KINDS for kind in kinds) else ()
    if artifact.binding.profile_digest is None:
        return ("RULE",)
    return ()


__all__ = [
    "M05_ACCEPTED_CONFIDENCE_BP",
    "PAGE_LIMIT",
    "EntityBatchReader",
    "Layer2CuratedPageSource",
    "is_m05_relation_projection",
    "processor_basis",
    "semantic_draft",
]
