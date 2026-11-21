"""Translation for the public L3-M01 V1 curated-read port; no L3 internals are imported."""

from __future__ import annotations

from typing import Any

from data_platform.layer3.curated_store.public.v1 import (
    AuthorizationContextV1,
    CuratedReadPortV1,
    CuratedReadRequestV1,
    CuratedReadResponseV1,
    CurrentVisibilityV1,
    GetEntityQueryV1,
    ListDocumentElementsQueryV1,
    ListFactsQueryV1,
    ListMembersQueryV1,
    ListRecordsQueryV1,
    ListRelationsQueryV1,
)

from ..application.ports import (
    CuratedCallOutcome,
    CuratedCallStatus,
    CuratedPortItem,
    CuratedPortRequest,
)
from ..domain.hits import (
    CanonicalEntity,
    CuratedRecord,
    DocumentElement,
    EntityMember,
    EntityRelation,
    FieldState,
    FieldValue,
    LineageState,
    NormalizedValue,
    SemanticFact,
    StructuredHit,
)
from ..domain.values import ArtifactReference, Classification, ItemIdentity

_QUERY_TYPES = {
    "GET_ENTITY": GetEntityQueryV1,
    "LIST_RECORDS": ListRecordsQueryV1,
    "LIST_FACTS": ListFactsQueryV1,
    "LIST_DOCUMENT_ELEMENTS": ListDocumentElementsQueryV1,
    "LIST_MEMBERS": ListMembersQueryV1,
    "LIST_RELATIONS": ListRelationsQueryV1,
}
_EXPECTED_ITEM = {
    "GET_ENTITY": "CANONICAL_ENTITY",
    "LIST_RECORDS": "CURATED_RECORD",
    "LIST_FACTS": "SEMANTIC_FACT",
    "LIST_DOCUMENT_ELEMENTS": "DOCUMENT_ELEMENT",
    "LIST_MEMBERS": "ENTITY_MEMBER",
    "LIST_RELATIONS": "ENTITY_RELATION",
}


class L3CuratedReadAdapter:
    def __init__(
        self, port: CuratedReadPortV1, *, accepted_producer_contract: bool = False
    ) -> None:
        self._port = port
        self._accepted = accepted_producer_contract

    def read(self, request: CuratedPortRequest) -> CuratedCallOutcome:
        if not self._accepted:
            raise RuntimeError("L3-M01 producer contract is not accepted for M03 execution")
        return from_l3_response(request, self._port.read(to_l3_request(request)))


def to_l3_request(request: CuratedPortRequest) -> CuratedReadRequestV1:
    if request.authorization is None:
        raise ValueError("server-owned authorization is required")
    auth = request.authorization
    query_type = _QUERY_TYPES.get(request.query_kind)
    if query_type is None:
        raise ValueError("structured query family is unsupported")
    return CuratedReadRequestV1(
        organization_id=request.organization_id,
        correlation_id=request.correlation_id,
        authorization=AuthorizationContextV1(
            principal_id=auth.principal_id,
            roles=auth.roles,
            data_scopes=auth.data_scopes,
            purpose_code=auth.purpose_code,
            policy_version=auth.policy_version,
        ),
        visibility=CurrentVisibilityV1(
            scope_key=request.scope_key,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            manifest_checksum=request.manifest_checksum,
            receipt_id=request.receipt_id,
            receipt_checksum=request.receipt_checksum,
            projection_version=request.projection_version,
        ),
        query=query_type(query_kind=request.query_kind, **dict(request.query_params)),
        limit=request.limit,
        cursor=None,
    )


def from_l3_response(
    request: CuratedPortRequest, response: CuratedReadResponseV1
) -> CuratedCallOutcome:
    status = {
        "OK": CuratedCallStatus.OK,
        "NOT_FOUND": CuratedCallStatus.NOT_FOUND,
        "DENIED": CuratedCallStatus.ACCESS_DENIED,
        "NOT_READY": CuratedCallStatus.NOT_READY,
        "FAILED": CuratedCallStatus.FAILED,
    }[response.status]
    translated: list[CuratedPortItem] = []
    for item in response.items:
        if item.membership.state == "REVOKED":
            raise ValueError("revoked membership cannot be returned")
        if item.body.item_type != _EXPECTED_ITEM[request.query_kind]:
            raise ValueError("item family contradicts structured query")
        translated.append(
            CuratedPortItem(
                request.organization_id,
                item.membership.scope_key,
                item.membership.manifest_id,
                item.membership.manifest_version,
                item.membership.manifest_checksum,
                request.receipt_id,
                request.receipt_checksum,
                request.projection_version,
                request.query_kind,
                map_l3_item(request.organization_id, item),
            )
        )
    return CuratedCallOutcome(
        status,
        request.request_id,
        response.correlation_id,
        response.organization_id,
        request.scope_key,
        tuple(translated),
        response.error.code if response.error else None,
        response.error.safe_message if response.error else None,
        response.next_cursor,
    )


def map_l3_item(organization_id: str, item: Any) -> StructuredHit:
    body = item.body
    fields: dict[str, FieldValue] = {}
    if body.item_type == "CURATED_RECORD":
        fields = {key: _field(value) for key, value in body.fields.items()}
        payload: Any = CuratedRecord(
            body.collection,
            body.source_record_reference,
            fields,
            body.business_key,
            body.event_at.isoformat() if body.event_at else None,
        )
    elif body.item_type == "DOCUMENT_ELEMENT":
        payload = DocumentElement(
            body.document_id,
            body.element_id,
            body.reading_order,
            body.role,
            body.text_checksum,
            body.citation_locator,
            body.parent_element_id,
            body.heading_path,
            body.page_number,
        )
    elif body.item_type == "CANONICAL_ENTITY":
        fields = {key: _field(value) for key, value in body.attributes.items()}
        payload = CanonicalEntity(body.entity_id, body.entity_type, body.entity_version, fields)
    elif body.item_type == "ENTITY_MEMBER":
        payload = EntityMember(
            body.entity_id,
            body.member_id,
            body.member_version_id,
            body.membership_state,
            body.decision_id,
            body.confidence_bp,
        )
    elif body.item_type == "ENTITY_RELATION":
        payload = EntityRelation(body.relation_id, body.subject_id, body.predicate, body.object_id)
    else:
        payload = SemanticFact(
            body.fact_id,
            body.fact_key,
            body.subject_ids,
            body.acceptance_basis,
            body.disposition,
            body.value,
        )
    return StructuredHit(
        ItemIdentity(body.row_key, body.item_type),
        organization_id,
        item.membership.scope_key,
        Classification(body.classification.level),
        fields,
        payload,
        ArtifactReference(item.artifact_id, item.artifact_checksum),
        f"{item.membership.manifest_id}:{item.membership.manifest_version}",
        LineageState.UNVERIFIED_REFERENCE,
        str(getattr(body, "citation_locator", "reference-only")),
        tuple(body.evidence_reference_ids),
        tuple(body.source_reference_ids),
    )


def _field(value: Any) -> FieldValue:
    normalized = _value(value.value) if value.state == "VALID" else None
    return FieldValue(
        FieldState(value.state),
        normalized,
        getattr(value, "empty_subtype", None),
        None,
        Classification(value.classification.level),
        tuple(value.evidence_reference_ids),
        value.field_checksum,
    )


def _value(value: Any) -> NormalizedValue:
    return NormalizedValue(
        value.kind,
        value.value,
        value.currency,
        value.unit,
        None,
        tuple(_value(item) for item in (value.items or ())),
        {key: _value(item) for key, item in (value.entries or {}).items()},
    )


__all__ = ["L3CuratedReadAdapter", "from_l3_response", "map_l3_item", "to_l3_request"]
