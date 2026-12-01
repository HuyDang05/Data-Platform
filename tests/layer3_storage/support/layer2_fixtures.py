"""Exact public Layer 2 objects (M04/M05/M06) used by Layer 3 materialization tests."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v2 import ExactRefV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    FieldState,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedValueV1,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1.outputs import (
    NormalizedRecordV1,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    CanonicalEntitySnapshotV2,
    EntityMembershipV2,
    EntityResolutionBatchPageV2,
    ExactEntityMemberRefV2,
    UpstreamEntityRelationRefV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import (
    ConfidenceBreakdownV1,
    EnrichmentValueV1,
    EvidenceBindingV1,
    ExactSemanticArtifactRefV1,
    ProcessorBasisV1,
    ProtectedPayloadRefV1,
    ReviewDispositionV1,
    SemanticArtifactLookupRequestV1,
    SemanticArtifactReadResponseV1,
    SemanticPolicyBindingV1,
    SemanticSubjectKind,
    SemanticSubjectRefV1,
    SemanticValueState,
)

ORG = "org-a"
CREATED = datetime(2026, 11, 18, tzinfo=UTC)


def sha(index: int) -> str:
    return f"{index:064x}"


def binding(asset_id: str) -> NormalizationInputBindingV1:
    return NormalizationInputBindingV1(
        organization_id=ORG,
        input_kind=InputKind.RAW_ENVELOPE_BATCH,
        artifact=ImmutableArtifactReferenceV1(
            artifact_id=UUID(int=40),
            artifact_kind="RAW_ENVELOPE_BATCH",
            artifact_version=1,
            checksum_sha256="2" * 64,
        ),
        source={
            "source_id": UUID(int=20),
            "config_version_id": UUID(int=21),
            "manifest_id": UUID(int=22),
            "manifest_version": 2,
            "reference_id": UUID(int=23),
            "asset_id": asset_id,
        },
        upstream_batch_checksum="2" * 64,
        input_binding_digest="b" * 64,
    )


POLICY = PolicyBindingV1(
    normalization_policy_id="norm-policy",
    normalization_policy_version="1.0",
    normalization_policy_checksum="c" * 64,
    mapping_policy_id="map",
    mapping_policy_version="1.0",
    mapping_policy_checksum="d" * 64,
    binding_digest="e" * 64,
)


def field(
    path: str, value: NormalizedValueV1 | None, index: int, *, state: str = "VALID"
) -> NormalizedFieldV1:
    return NormalizedFieldV1(
        field_id=sha(index),
        canonical_path=path,
        state=FieldState(state),
        value=value,
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=binding("x").artifact,
                source_identity="record",
                source_path=path,
            ),
        ),
        mapping_rule_id="rule",
        transformation_reason="POLICY_NORMALIZATION",
        field_checksum=sha(index + 1000),
    )


def record(
    index: int, *, rejected: bool = False, asset_id: str = "asset-mongo-1"
) -> NormalizedRecordV1:
    return NormalizedRecordV1(
        organization_id=ORG,
        run_id=UUID(int=2),
        step_run_id=UUID(int=7),
        output_id=sha(index),
        output_version=1,
        input_binding=binding(asset_id),
        policy_binding=POLICY,
        completeness=Completeness.COMPLETE,
        fields=(
            field("/email", NormalizedValueV1(kind=ValueKind.EMAIL, value="a@b.vn"), index * 10),
            field(
                "/amount",
                NormalizedValueV1(kind=ValueKind.MONEY, value="12.50", currency="VND"),
                index * 10 + 1,
            ),
            field("/note", None, index * 10 + 2, state="MISSING"),
        ),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=CREATED,
        output_checksum=sha(index + 500),
        source_record_id=sha(index + 900),
        rejected=rejected,
    )


def document(index: int, texts: list[tuple[DocumentElementKind, str]]) -> NormalizedArtifactV1:
    elements = tuple(
        NormalizedDocumentElementV1(
            document_element_id=UUID(int=index * 1000 + position),
            element_kind=kind,
            reading_order=position,
            citation_locator_id=UUID(int=index * 2000 + position),
            fields=(
                field(
                    "/text",
                    NormalizedValueV1(kind=ValueKind.TEXT, value=text),
                    index * 100 + position,
                ),
            ),
            element_checksum=sha(index * 1000 + position),
        )
        for position, (kind, text) in enumerate(texts, start=1)
    )
    return NormalizedArtifactV1(
        organization_id=ORG,
        run_id=UUID(int=2),
        step_run_id=UUID(int=7),
        output_id=sha(index),
        output_version=1,
        input_binding=binding("asset-pdf-1"),
        policy_binding=POLICY,
        completeness=Completeness.COMPLETE,
        fields=elements[0].fields,
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=CREATED,
        output_checksum=sha(index + 7),
        document_version_id="8" * 64,
        elements=elements,
    )


class V1PageStore:
    """``ReadNormalizedPage``-shaped callable over fixed sealed V1 pages keyed by cursor."""

    def __init__(self, batch_id: UUID, root: str, pages: list[tuple[Any, ...]]) -> None:
        self.reads: list[Any] = []
        self._pages: dict[str | None, NormalizationBatchPageV1] = {}
        cursor: str | None = None
        for position, outputs in enumerate(pages):
            following = f"c{position + 1}" if position + 1 < len(pages) else None
            self._pages[cursor] = NormalizationBatchPageV1(
                organization_id=ORG,
                batch_id=batch_id,
                root_checksum=root,
                outputs=outputs,
                next_cursor=following,
                page_checksum=sha(7000 + position),
            )
            cursor = following

    def __call__(self, request: Any) -> NormalizationBatchPageV1:
        self.reads.append(request)
        page = self._pages[request.cursor]
        if page.root_checksum != request.root_checksum:
            raise ValueError("L2-M04-NOT-FOUND")
        return page


def snapshot(entity_id: str, entity_type: str, index: int) -> CanonicalEntitySnapshotV2:
    checksum = sha(index)
    member = ExactEntityMemberRefV2(
        organization_id=ORG,
        logical_member_id=sha(index + 1),
        member_version_id=sha(index + 2),
        entity_type=entity_type,
        normalized_output=ExactRefV1(
            owner="L2-M04",
            kind="NORMALIZED_OUTPUT",
            organization_id=ORG,
            object_id=f"output-{entity_id}",
            version=1,
            schema_name="normalization.output",
            schema_version="2.0",
            checksum=checksum,
        ),
        evidence_root=sha(index + 3),
        member_checksum=sha(index + 4),
    )
    membership = EntityMembershipV2(
        organization_id=ORG,
        entity_id=entity_id,
        snapshot_id=checksum,
        member=member,
        decision_id=sha(index + 5),
        state="ACTIVE",
        membership_checksum=sha(index + 6),
    )
    return CanonicalEntitySnapshotV2(
        organization_id=ORG,
        entity_id=entity_id,
        entity_type=entity_type,
        snapshot_id=checksum,
        snapshot_version=1,
        memberships=(membership,),
        policy_checksum=sha(index + 7),
        snapshot_checksum=sha(index + 8),
    )


def relation(
    index: int, relation_type: str, source: str, target: str
) -> UpstreamEntityRelationRefV2:
    return UpstreamEntityRelationRefV2(
        organization_id=ORG,
        relation_id=sha(index),
        relation_type=relation_type,
        source_entity_id=source,
        target_entity_id=target,
        evidence_root=sha(index + 1),
        relation_checksum=sha(index + 2),
    )


class EntityPages:
    """M05 V2 reader over fixed pages of (snapshots, memberships, relations)."""

    def __init__(self, batch_id: UUID, root: str, pages: list[tuple[Any, Any, Any]]) -> None:
        self.reads: list[Any] = []
        self._pages: dict[str | None, EntityResolutionBatchPageV2] = {}
        cursor: str | None = None
        for position, (snapshots, memberships, relations) in enumerate(pages):
            following = f"e{position + 1}" if position + 1 < len(pages) else None
            self._pages[cursor] = EntityResolutionBatchPageV2(
                organization_id=ORG,
                batch_id=batch_id,
                batch_version=1,
                root_checksum=root,
                snapshots=tuple(snapshots),
                memberships=tuple(memberships),
                relations=tuple(relations),
                next_cursor=following,
                page_checksum=sha(8000 + position),
            )
            cursor = following

    def read_page(self, request: Any) -> EntityResolutionBatchPageV2:
        self.reads.append(request)
        return self._pages[request.cursor]


def _ref(owner: str, kind: str, object_id: str) -> ExactRefV1:
    return ExactRefV1(
        owner=owner,
        kind=kind,
        organization_id=ORG,
        object_id=object_id,
        version=1,
        schema_name=f"{owner.lower()}.{kind.lower()}",
        schema_version="1.0",
        checksum="c" * 64,
    )


def semantic_artifact(artifact_id: str, checksum: str) -> SemanticArtifactReadResponseV1:
    artifact = EnrichmentValueV1(
        organization_id=ORG,
        artifact_id=artifact_id,
        logical_id=f"logical-{artifact_id}",
        version=1,
        subject=SemanticSubjectRefV1(
            kind=SemanticSubjectKind.RECORD,
            reference=_ref("L2-M04", "NORMALIZED_RECORD", "record-1"),
        ),
        semantic_key="customer.order_count",
        payload=ProtectedPayloadRefV1(
            payload_ref=f"encrypted://{artifact_id}",
            payload_checksum="9" * 64,
            encryption_key_ref="secret-ref:m06",
        ),
        processors=(
            ProcessorBasisV1(
                processor_kind="RULE",
                processor_id="count",
                processor_version="1",
                processor_checksum="c" * 64,
            ),
        ),
        evidence=(
            EvidenceBindingV1(
                evidence=_ref("L2-M04", "EVIDENCE", "evidence-1"), support_role="PRIMARY"
            ),
        ),
        evidence_root="c" * 64,
        support_coverage_bp=10000,
        confidence=ConfidenceBreakdownV1(
            processor_bp=8000,
            evidence_bp=8000,
            source_bp=8000,
            consistency_bp=8000,
            raw_score_bp=8000,
            decision_score_bp=8000,
            calibration_state="CALIBRATED",
        ),
        disposition=ReviewDispositionV1(
            state="ACCEPTED",
            machine_score_bp=8000,
            applied_review_receipt=_ref("L2-M08", "REVIEW_RECEIPT", "review-1"),
        ),
        binding=SemanticPolicyBindingV1(
            policy_root="c" * 64, context_root="c" * 64, schema_root="c" * 64
        ),
        artifact_checksum=checksum,
        created_at=CREATED,
        value_state=SemanticValueState.VALID,
        datatype="INTEGER",
    )
    return SemanticArtifactReadResponseV1(
        reference=ExactSemanticArtifactRefV1(
            organization_id=ORG,
            artifact_id=artifact_id,
            logical_id=artifact.logical_id,
            version=1,
            artifact_kind="ENRICHMENT_VALUE",
            checksum=checksum,
            disposition="ACCEPTED",
            acceptance_basis="HUMAN_REVIEWED",
        ),
        artifact=artifact,
    )


class SemanticLookup:
    def __init__(self, responses: dict[str, SemanticArtifactReadResponseV1]) -> None:
        self._responses = responses

    def lookup_artifact(
        self, request: SemanticArtifactLookupRequestV1
    ) -> SemanticArtifactReadResponseV1:
        response = self._responses[request.artifact_id]
        if response.reference.checksum != request.checksum:
            raise ValueError("semantic artifact binding mismatch")
        return response

    def read_payloads(self, organization_id: str, payload_checksums: Any) -> dict[str, Any]:
        del organization_id
        return dict.fromkeys(payload_checksums, 3)


__all__ = [
    "CREATED",
    "ORG",
    "EntityPages",
    "SemanticLookup",
    "V1PageStore",
    "document",
    "record",
    "relation",
    "semantic_artifact",
    "sha",
    "snapshot",
]
