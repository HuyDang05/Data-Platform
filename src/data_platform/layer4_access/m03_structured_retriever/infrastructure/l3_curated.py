"""Translation for the public L3-M01 V1 curated-read port; no L3 internals are imported.

Each L3 item is translated twice: into the domain hit the application validates, and losslessly
into the public ``StructuredEvidenceHitV1`` (the L4-M03 result contract mirrors the L3 item
shapes), which is carried on the domain hit so nothing the store returned is dropped — including
document element text, item/artifact versions and per-field classification bindings.
"""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    AuthorizationContextV1,
    CuratedReadPortV1,
    CuratedReadRequestV1,
    CuratedReadResponseV1,
    CurrentVisibilityV1,
    GetEntityQueryV1,
    ListDocumentElementsQueryV1,
    ListEntityRecordsQueryV1,
    ListFactsQueryV1,
    ListMembersQueryV1,
    ListRecordsQueryV1,
    ListRelationsQueryV1,
)
from data_platform.layer3_storage.m01_curated_store.public.v1.read import PinnedManifestVisibilityV1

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
from ..public.v1.retrieval import StructuredEvidenceHitV1

_QUERY_TYPES = {
    "GET_ENTITY": GetEntityQueryV1,
    "LIST_RECORDS": ListRecordsQueryV1,
    "LIST_FACTS": ListFactsQueryV1,
    "LIST_DOCUMENT_ELEMENTS": ListDocumentElementsQueryV1,
    "LIST_MEMBERS": ListMembersQueryV1,
    "LIST_RELATIONS": ListRelationsQueryV1,
    "LIST_ENTITY_RECORDS": ListEntityRecordsQueryV1,
}
_EXPECTED_ITEM = {
    "GET_ENTITY": "CANONICAL_ENTITY",
    "LIST_RECORDS": "CURATED_RECORD",
    "LIST_FACTS": "SEMANTIC_FACT",
    "LIST_DOCUMENT_ELEMENTS": "DOCUMENT_ELEMENT",
    "LIST_MEMBERS": "ENTITY_MEMBER",
    "LIST_RELATIONS": "ENTITY_RELATION",
    "LIST_ENTITY_RECORDS": "CURATED_RECORD",
}
#: The L3 error code is more specific than its status (a stale CURRENT tuple is a snapshot
#: mismatch for the caller to re-resolve, not a store outage).
_ERROR_STATUS = {
    "L3-M01-VISIBILITY-MISMATCH": CuratedCallStatus.SNAPSHOT_MISMATCH,
    "L3-M01-CURSOR-INVALID": CuratedCallStatus.CURSOR_INVALID,
    "L3-M01-FORBIDDEN": CuratedCallStatus.ACCESS_DENIED,
    "L3-M01-TENANT-MISMATCH": CuratedCallStatus.ACCESS_DENIED,
    "L3-M01-NOT-READY": CuratedCallStatus.NOT_READY,
}
#: Item-level fields of the L3 body that the public hit carries outside the payload.
_ITEM_LEVEL = frozenset(
    {
        "row_key",
        "item_version",
        "item_checksum",
        "classification",
        "evidence_reference_ids",
        "source_reference_ids",
        "source_asset_id",
    }
)


class L3CuratedReadAdapter:
    def __init__(
        self, port: CuratedReadPortV1, *, accepted_producer_contract: bool = False
    ) -> None:
        self._port = port
        self._accepted = accepted_producer_contract

    def read(self, request: CuratedPortRequest) -> CuratedCallOutcome:
        if not self._accepted:
            raise RuntimeError("L3-M01 producer contract is not accepted for M03 execution")
        try:
            response = self._port.read(to_l3_request(request))
        except (PermissionError, ValueError) as error:
            # The owner signals refusals by raising its public error code; anything else is a
            # dependency failure and propagates to the use case unchanged.
            code = str(error.args[0]) if error.args else ""
            status = _ERROR_STATUS.get(code)
            if status is None:
                raise
            return CuratedCallOutcome(
                status,
                request.request_id,
                request.correlation_id,
                request.organization_id,
                request.scope_key,
                (),
                code,
                "curated read was refused",
            )
        return from_l3_response(request, response)


def to_l3_request(request: CuratedPortRequest) -> CuratedReadRequestV1:
    if request.authorization is None:
        raise ValueError("server-owned authorization is required")
    auth = request.authorization
    query_type = _QUERY_TYPES.get(request.query_kind)
    if query_type is None:
        raise ValueError("structured query family is unsupported")
    visibility: CurrentVisibilityV1 | PinnedManifestVisibilityV1
    if request.selector_mode == "PINNED_MANIFEST":
        visibility = PinnedManifestVisibilityV1(
            scope_key=request.scope_key,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            manifest_checksum=request.manifest_checksum,
            historical_access_reason=request.historical_access_reason,
        )
    else:
        visibility = CurrentVisibilityV1(
            scope_key=request.scope_key,
            manifest_id=request.manifest_id,
            manifest_version=request.manifest_version,
            manifest_checksum=request.manifest_checksum,
            receipt_id=request.receipt_id,
            receipt_checksum=request.receipt_checksum,
            projection_version=request.projection_version,
        )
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
        visibility=visibility,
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
    if response.error is not None and status is not CuratedCallStatus.OK:
        status = _ERROR_STATUS.get(response.error.code, status)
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
    error = response.error
    if status is CuratedCallStatus.OK and not translated and response.next_cursor is None:
        # An empty authorized page is a no-match answer, not an empty success.
        status = CuratedCallStatus.NOT_FOUND
    if status is CuratedCallStatus.NOT_FOUND:
        error = None  # the owner's NOT-FOUND code carries no information beyond the status
    return CuratedCallOutcome(
        status,
        request.request_id,
        response.correlation_id,
        response.organization_id,
        request.scope_key,
        tuple(translated),
        error.code if error else None,
        error.safe_message if error else None,
        response.next_cursor,
    )


def public_hit(organization_id: str, item: Any) -> StructuredEvidenceHitV1:
    """Lossless public projection of one L3 curated item (fails closed on drift)."""
    body = item.body
    data = body.model_dump(mode="json")
    payload = {key: value for key, value in data.items() if key not in _ITEM_LEVEL}
    try:
        return StructuredEvidenceHitV1.model_validate(
            {
                "organization_id": organization_id,
                "scope_key": item.membership.scope_key,
                "manifest_id": item.membership.manifest_id,
                "manifest_version": item.membership.manifest_version,
                "manifest_checksum": item.membership.manifest_checksum,
                "item_kind": body.item_type,
                "item_identity": body.row_key,
                "item_version": body.item_version,
                "item_checksum": body.item_checksum,
                "artifact_id": item.artifact_id,
                "artifact_version": item.artifact_version,
                "artifact_checksum": item.artifact_checksum,
                "classification": data["classification"],
                "evidence_reference_ids": data["evidence_reference_ids"],
                "source_reference_ids": data["source_reference_ids"],
                "payload": payload,
            }
        )
    except ValidationError as error:
        raise ValueError("L3 item does not fit the public structured hit contract") from error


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
            body.text,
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
        public_hit(organization_id, item),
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


__all__ = [
    "L3CuratedReadAdapter",
    "from_l3_response",
    "map_l3_item",
    "public_hit",
    "to_l3_request",
]
