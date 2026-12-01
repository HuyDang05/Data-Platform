from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1 import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.domain.errors import (
    NormalizationError,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    Completeness,
    DocumentElementKind,
    FieldState,
    InputKind,
    NormalizationBatchPageV1,
    NormalizationBatchReadRequestV1,
    NormalizationBatchReferenceV1,
    NormalizationInputBindingV1,
    NormalizedArtifactV1,
    NormalizedDocumentElementV1,
    NormalizedFieldV1,
    NormalizedRecordV1,
    NormalizedValueV1,
    OutputKind,
    PolicyBindingV1,
    RawEvidenceReferenceV1,
    ValueKind,
)
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.layer2_runtime import (
    Layer2ManagementFacade,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.normalized_output_preview import (
    BatchSummary,
    decode_preview_cursor,
    encode_preview_cursor,
    project_output,
)
from tests.layer5_management.m01_management_gateway.unit.test_layer2_runtime_projection import (
    _fixture,
)

ROOT = "3" * 64
BATCH_ID = UUID(int=41)
UPSTREAM = ImmutableArtifactReferenceV1(
    artifact_id=UUID(int=40),
    artifact_kind="RAW_ENVELOPE_BATCH",
    artifact_version=1,
    checksum_sha256="2" * 64,
)
BINDING = NormalizationInputBindingV1(
    organization_id="org-a",
    input_kind=InputKind.RAW_ENVELOPE_BATCH,
    artifact=UPSTREAM,
    source={
        "source_id": UUID(int=20),
        "config_version_id": UUID(int=21),
        "manifest_id": UUID(int=22),
        "manifest_version": 2,
        "reference_id": UUID(int=23),
        "asset_id": "asset-b",
    },
    upstream_batch_checksum="2" * 64,
    input_binding_digest="b" * 64,
)
POLICY = PolicyBindingV1(
    normalization_policy_id="norm",
    normalization_policy_version="1.0",
    normalization_policy_checksum="c" * 64,
    mapping_policy_id="map",
    mapping_policy_version="1.0",
    mapping_policy_checksum="d" * 64,
    binding_digest="e" * 64,
)


def _field(path: str, value: NormalizedValueV1 | None, *, index: int) -> NormalizedFieldV1:
    return NormalizedFieldV1(
        field_id=f"{index:064x}",
        canonical_path=path,
        state=FieldState.VALID if value is not None else FieldState.MISSING,
        value=value,
        evidence=(
            RawEvidenceReferenceV1(
                upstream_artifact=UPSTREAM,
                source_identity="record",
                source_path=path.replace("/", "/src_"),
            ),
        ),
        mapping_rule_id=path.strip("/"),
        transformation_reason="POLICY_NORMALIZATION",
        field_checksum="f" * 64,
    )


def _record(index: int) -> NormalizedRecordV1:
    return NormalizedRecordV1(
        organization_id="org-a",
        run_id=UUID(int=2),
        step_run_id=UUID(int=7),
        output_id=f"{index + 100:064x}",
        output_version=1,
        input_binding=BINDING,
        policy_binding=POLICY,
        completeness=Completeness.REVIEW_REQUIRED,
        fields=(
            _field(
                "/name",
                NormalizedValueV1(kind=ValueKind.TEXT, value=f"Khách {index}"),
                index=1,
            ),
            _field(
                "/balance",
                NormalizedValueV1(kind=ValueKind.MONEY, value="10.50", currency="VND"),
                index=2,
            ),
            _field("/email", None, index=3),
        ),
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 16, tzinfo=UTC),
        output_checksum="6" * 64,
        source_record_id=f"{index + 200:064x}",
    )


def _facade(
    pages: dict[str | None, NormalizationBatchPageV1], count: int
) -> tuple[Layer2ManagementFacade, list[NormalizationBatchReadRequestV1]]:
    facade, _original, _replay = _fixture()
    reads: list[NormalizationBatchReadRequestV1] = []

    def resolver(request: Any) -> NormalizationBatchReferenceV1:
        if request.artifact.checksum_sha256 != ROOT:
            raise NormalizationError("L2-M04-NOT-FOUND")
        return NormalizationBatchReferenceV1(
            organization_id="org-a",
            batch_id=BATCH_ID,
            output_kind=OutputKind.NORMALIZED_RECORD,
            output_count=count,
            root_checksum=ROOT,
            terminal_checkpoint_id=UUID(int=9),
        )

    def reader(request: NormalizationBatchReadRequestV1) -> NormalizationBatchPageV1:
        reads.append(request)
        return pages[request.cursor]

    facade._normalization_resolver = resolver
    facade._normalized_page_reader = reader
    return facade, reads


def _page(outputs: tuple[NormalizedRecordV1, ...], next_cursor: str | None) -> Any:
    return NormalizationBatchPageV1(
        organization_id="org-a",
        batch_id=BATCH_ID,
        root_checksum=ROOT,
        outputs=outputs,
        next_cursor=next_cursor,
        page_checksum="9" * 64,
    )


def _two_pages() -> dict[str | None, NormalizationBatchPageV1]:
    return {
        None: _page((_record(0), _record(1)), "2"),
        "2": _page((_record(2),), None),
    }


@pytest.mark.unit
def test_output_page_walks_sealed_m04_pages_with_stable_positions() -> None:
    facade, reads = _facade(_two_pages(), 3)
    run_id, artifact_id = str(UUID(int=2)), str(UUID(int=41))

    first = facade.normalized_output_page("org-a", run_id, artifact_id, cursor=None, limit=1)
    second = facade.normalized_output_page(
        "org-a", run_id, artifact_id, cursor=first["next_cursor"], limit=5
    )
    third = facade.normalized_output_page(
        "org-a", run_id, artifact_id, cursor=second["next_cursor"], limit=5
    )

    assert [item["position"] for item in first["items"]] == [0]
    assert [item["position"] for item in second["items"]] == [1]
    assert [item["position"] for item in third["items"]] == [2]
    assert third["next_cursor"] is None
    assert first["output_count"] == 3
    assert first["output_kind"] == "NORMALIZED_RECORD"
    assert first["asset_id"] == "asset-b"
    assert first["data_kind"] == "MONGODB_DOCUMENTS"
    assert {request.consumer_module for request in reads} == {"L5-MANAGEMENT"}
    record = first["items"][0]
    assert record["values"] == {"/name": "Khách 0", "/balance": "10.50 VND", "/email": None}
    assert record["state_counts"] == {"MISSING": 1, "VALID": 2}
    assert record["fields"][0]["source_paths"] == ["/src_name"]
    assert record["raw"]["output_id"] == record["output_id"]


@pytest.mark.unit
def test_summary_scans_every_page_and_is_cached() -> None:
    facade, reads = _facade(_two_pages(), 3)
    run_id, artifact_id = str(UUID(int=2)), str(UUID(int=41))

    summary = facade.normalized_output_summary("org-a", run_id, artifact_id)
    again = facade.normalized_output_summary("org-a", run_id, artifact_id)

    assert summary == again
    assert len(reads) == 2
    assert summary["output_count"] == 3
    assert summary["completeness"] == {"REVIEW_REQUIRED": 3}
    by_path = {item["canonical_path"]: item for item in summary["fields"]}
    assert by_path["/name"]["valid"] == 3
    assert by_path["/name"]["valid_ratio"] == 1.0
    assert by_path["/email"]["state_counts"] == {"MISSING": 3}
    assert by_path["/balance"]["value_kinds"] == {"MONEY": 3}


@pytest.mark.unit
def test_only_m04_artifacts_of_the_run_are_readable() -> None:
    facade, _reads = _facade(_two_pages(), 3)
    replay = str(UUID(int=2))

    for run_id, artifact_id in (
        (replay, str(UUID(int=40))),  # M02 output of the same run
        (replay, str(UUID(int=99))),
        (str(UUID(int=1)), str(UUID(int=41))),  # cancelled original has no M04 output
        ("not-a-uuid", str(UUID(int=41))),
    ):
        with pytest.raises(GatewayUnavailable) as error:
            facade.normalized_output_page("org-a", run_id, artifact_id, cursor=None, limit=5)
        assert error.value.status_code == 404
    with pytest.raises(GatewayUnavailable) as error:
        facade.normalized_output_page("org-b", replay, str(UUID(int=41)), cursor=None, limit=5)
    assert error.value.status_code == 404


@pytest.mark.unit
def test_cursor_round_trip_and_invalid_cursor() -> None:
    assert decode_preview_cursor(encode_preview_cursor("500", 25, 525)) == ("500", 25, 525)
    assert decode_preview_cursor(None) == (None, 0, 0)
    for bad in ("%%%", encode_preview_cursor(None, -1, 0), "eyJ4IjoxfQ"):
        with pytest.raises(GatewayUnavailable) as error:
            decode_preview_cursor(bad)
        assert error.value.status_code == 422


@pytest.mark.unit
def test_document_artifact_projection_keeps_reading_order_and_text() -> None:
    heading = NormalizedDocumentElementV1(
        document_element_id=UUID(int=501),
        element_kind=DocumentElementKind.HEADING,
        reading_order=1,
        citation_locator_id=UUID(int=601),
        fields=(_field("/text", NormalizedValueV1(kind=ValueKind.TEXT, value="Tiêu đề"), index=4),),
        element_checksum="a" * 64,
    )
    paragraph = NormalizedDocumentElementV1(
        document_element_id=UUID(int=502),
        element_kind=DocumentElementKind.PARAGRAPH,
        reading_order=2,
        citation_locator_id=UUID(int=602),
        fields=(
            _field(
                "/text",
                NormalizedValueV1(kind=ValueKind.TEXT, value="Nội dung"),
                index=5,
            ),
        ),
        element_checksum="b" * 64,
    )
    artifact = NormalizedArtifactV1(
        organization_id="org-a",
        run_id=UUID(int=2),
        step_run_id=UUID(int=7),
        output_id="7" * 64,
        output_version=1,
        input_binding=BINDING,
        policy_binding=POLICY,
        completeness=Completeness.COMPLETE,
        fields=heading.fields + paragraph.fields,
        lineage_root="4" * 64,
        observation_root="5" * 64,
        created_at=datetime(2026, 11, 16, tzinfo=UTC),
        output_checksum="6" * 64,
        document_version_id="8" * 64,
        elements=(heading, paragraph),
    )

    projected = project_output(artifact, 0)
    summary = BatchSummary()
    summary.add(artifact)

    assert [(item["element_kind"], item["text"]) for item in projected["elements"]] == [
        ("HEADING", "Tiêu đề"),
        ("PARAGRAPH", "Nội dung"),
    ]
    assert projected["element_count"] == 2
    assert "values" not in projected
    totals = summary.as_dict()
    assert totals["element_kinds"] == {"HEADING": 1, "PARAGRAPH": 1}
    assert totals["text_characters"] == len("Tiêu đề") + len("Nội dung")
