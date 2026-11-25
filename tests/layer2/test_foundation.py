"""Layer 2 foundation contracts, gates, fixtures, and development adapter tests."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import UUID
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from data_platform.layer2.composition import (
    Layer2CapabilityGate,
    build_layer2_foundation_composition,
)
from data_platform.layer2.contracts.v1 import (
    CommitArtifactRequestV1,
    CorrelationContextV1,
    ImmutableArtifactReferenceV1,
    ProcessingContextV1,
    ProvenanceReferenceV1,
    StageArtifactRequestV1,
    artifact_idempotency_key,
)
from data_platform.layer2.infrastructure.local_artifacts import LocalArtifactSinkError

FIXTURES = Path("tests/layer2/fixtures/gold/gold-v1")


def _stage_request(content: bytes) -> StageArtifactRequestV1:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID("00000000-0000-4000-8000-000000000201"),
        artifact_kind="NORMALIZED_RECORDS",
        artifact_version=1,
        checksum_sha256=sha256(content).hexdigest(),
    )
    context = ProcessingContextV1(
        organization_id="org-gold",
        execution_id=UUID("00000000-0000-4000-8000-000000000202"),
        requested_at=datetime(2026, 10, 26, tzinfo=UTC),
        correlation=CorrelationContextV1(
            correlation_id=UUID("00000000-0000-4000-8000-000000000203")
        ),
    )
    return StageArtifactRequestV1(
        context=context,
        artifact=artifact,
        provenance=ProvenanceReferenceV1(source_artifacts=(artifact,)),
        media_type="application/x-ndjson",
        size_bytes=len(content),
        idempotency_key=artifact_idempotency_key(context.organization_id, artifact),
    )


@pytest.mark.contract
def test_artifact_request_requires_deterministic_idempotency_key() -> None:
    valid = _stage_request(b'{"id":"C-001"}\n')
    body = valid.model_dump()
    body["idempotency_key"] = "0" * 64

    with pytest.raises(ValidationError, match="idempotency_key"):
        StageArtifactRequestV1.model_validate(body)


@pytest.mark.unit
def test_local_artifact_sink_is_idempotent_and_replaceable(tmp_path: Path) -> None:
    content = b'{"id":"C-001"}\n'
    request = _stage_request(content)
    composition = build_layer2_foundation_composition(
        Layer2CapabilityGate(True, "checkpoint", enable_local_artifact_sink=True),
        local_artifact_root=tmp_path,
    )
    assert composition.artifact_port is not None
    assert composition.business_runtime_mounted is False

    first = composition.artifact_port.stage(request, content)
    duplicate = composition.artifact_port.stage(request, content)
    assert first == duplicate

    committed = composition.artifact_port.commit(
        CommitArtifactRequestV1(
            context=request.context,
            artifact=request.artifact,
            stage_receipt_id=first.receipt_id,
            idempotency_key=request.idempotency_key,
        )
    )
    assert committed.state == "COMMITTED"
    assert (
        composition.artifact_port.commit(
            CommitArtifactRequestV1(
                context=request.context,
                artifact=request.artifact,
                stage_receipt_id=first.receipt_id,
                idempotency_key=request.idempotency_key,
            )
        )
        == committed
    )


@pytest.mark.security
def test_layer2_composition_and_local_sink_fail_closed(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="CP-L2-00"):
        build_layer2_foundation_composition(Layer2CapabilityGate(False, "development"))
    with pytest.raises(ValueError, match="production"):
        build_layer2_foundation_composition(
            Layer2CapabilityGate(True, "production", enable_local_artifact_sink=True),
            local_artifact_root=tmp_path,
        )
    with pytest.raises(ValueError, match="local_artifact_root"):
        build_layer2_foundation_composition(
            Layer2CapabilityGate(True, "development", enable_local_artifact_sink=True)
        )

    composition = build_layer2_foundation_composition(
        Layer2CapabilityGate(True, "development", enable_local_artifact_sink=True),
        local_artifact_root=tmp_path,
    )
    request = _stage_request(b"expected")
    assert composition.artifact_port is not None
    with pytest.raises(LocalArtifactSinkError, match="SIZE-MISMATCH"):
        composition.artifact_port.stage(request, b"wrong")


@pytest.mark.contract
def test_shared_mongodb_gold_documents_have_stable_identity_and_checksum() -> None:
    fixture = json.loads((FIXTURES / "mongodb-documents-v1.json").read_text(encoding="utf-8"))
    assert set(fixture["collections"]) == {"customers", "orders", "tickets"}
    documents = [item for values in fixture["collections"].values() for item in values]
    assert len({item["immutable_id"] for item in documents}) == len(documents)
    for item in documents:
        assert sha256(item["canonical_json"].encode()).hexdigest() == item["checksum_sha256"]
        assert isinstance(json.loads(item["canonical_json"]), dict)
    assert fixture["expected_citations"]
    assert fixture["expected_entities"]
    assert fixture["expected_relations"]
    assert fixture["edge_cases"]


@pytest.mark.contract
def test_shared_drive_gold_files_are_readable_and_checksum_verified() -> None:
    names = ("drive-pdf-v1.json", "drive-docx-v1.json", "drive-txt-v1.json")
    fixtures = [json.loads((FIXTURES / name).read_text(encoding="utf-8")) for name in names]
    assert {item["mime_type"] for item in fixtures} == {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
    for item in fixtures:
        content = base64.b64decode(item["content_base64"], validate=True)
        assert len(content) == item["size"]
        assert sha256(content).hexdigest() == item["checksum_sha256"]
        assert item["expected_citations"] and item["expected_entities"]
        assert item["expected_relations"] and item["edge_cases"]
    assert base64.b64decode(fixtures[0]["content_base64"]).startswith(b"%PDF-")
    with ZipFile(BytesIO(base64.b64decode(fixtures[1]["content_base64"]))) as document:
        assert "word/document.xml" in document.namelist()
    assert base64.b64decode(fixtures[2]["content_base64"]).decode("utf-8").endswith("\n")


@pytest.mark.architecture
def test_layer2_migration_namespace_is_independent_with_one_module_lineage() -> None:
    config = Path("migrations/alembic-layer2.ini").read_text(encoding="utf-8")
    environment = Path("migrations/layer2/env.py").read_text(encoding="utf-8")
    revisions = tuple(Path("migrations/layer2/versions").glob("*.py"))
    assert "version_table = alembic_version_layer2" in config
    assert "version_table_schema = layer2_processing" in config
    assert 'LAYER2_SCHEMA = "layer2_processing"' in environment
    for metadata in (
        "M01Base.metadata",
        "M02Base.metadata",
        "M03Base.metadata",
        "M04Base.metadata",
        "M05Base.metadata",
        "M06Base.metadata",
        "M07Base.metadata",
        "M08Base.metadata",
    ):
        assert metadata in environment
    assert sorted(path.name for path in revisions) == [
        "l2c_0001_observation_lineage.py",
        "l2c_0002_output_lineage_lookup.py",
        "l2m01_0001_processing_workflow.py",
        "l2m02_0001_nosql_ingestion.py",
        "l2m03_0001_document_extraction.py",
        "l2m04_0001_cleaning_normalization.py",
        "l2m05_0001_entity_resolution.py",
        "l2m06_0001_semantic_enrichment.py",
        "l2m07_0001_chunking_embedding.py",
        "l2m08_0001_quality_review_publication.py",
        "l2r_0001_runtime_payloads.py",
        "l2w1_0001_data_correctness.py",
        "l2w2_0001_normalization_policies.py",
        "l2w3_0001_entity_resolution_runtime.py",
        "l2w4_0001_durable_publication.py",
        "l2w5_0001_review_scope_semantics.py",
    ]
