from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any, cast
from uuid import UUID

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from data_platform.layer2.contracts.v1 import (
    CorrelationContextV1,
    ImmutableArtifactReferenceV1,
    ProcessingContextV1,
    ProvenanceReferenceV1,
    artifact_idempotency_key,
)
from data_platform.layer2.contracts.v2 import StageArtifactRequestV2
from data_platform.layer2.contracts.v3 import FinalPublicationCommitRequestV3
from data_platform.layer2.processing_workflow.application.commands.apply_m08_status_v2 import (
    M08RunProjection,
)
from data_platform.layer2.processing_workflow.application.commands.consume_m08_completion import (
    consume_completion,
)
from data_platform.layer2.processing_workflow.public.v2.review import M08FinalCompletionV2
from data_platform.layer2.publication.application import DurableArtifactService
from data_platform.layer2.publication.infrastructure.db import SqlArtifactCatalog
from data_platform.layer2.publication.infrastructure.db.models import Base as PublicationBase
from data_platform.layer2.publication.infrastructure.encryption import EnvelopeCipher
from data_platform.layer2.publication.infrastructure.final_publication_v3 import (
    DurableFinalPublicationBridgeV3,
    FinalPublicationArtifactV3,
)
from data_platform.layer2.publication.infrastructure.storage import ObjectMetadata
from data_platform.layer2.quality_review.application.durable_publication import (
    DurablePublicationService,
)
from data_platform.layer2.quality_review.domain.artifacts import ArtifactEntry, ArtifactGroup
from data_platform.layer2.quality_review.domain.manifests import (
    ArtifactManifest,
    ManifestLifecycle,
)
from data_platform.layer2.quality_review.infrastructure.db.models import Base as QualityBase
from data_platform.layer2.quality_review.infrastructure.db.unit_of_work import SqlAlchemyUnitOfWork
from data_platform.layer2.quality_review.ports.persistence import UnitOfWork
from data_platform.layer2.quality_review.public.v1 import QualityReportV1
from data_platform.layer2.quality_review.public.v1.common import (
    ExactRefV1,
    PagedSetRefV1,
)

ZERO = "0" * 64


class MemoryObjects:
    def __init__(self) -> None:
        self.values: dict[str, tuple[bytes, dict[str, str]]] = {}

    def put(self, key: str, body: bytes, metadata: dict[str, str]) -> None:
        self.values[key] = (body, metadata)

    def get(self, key: str) -> bytes:
        return self.values[key][0]

    def head(self, key: str) -> ObjectMetadata | None:
        value = self.values.get(key)
        return None if value is None else ObjectMetadata(key, len(value[0]), value[1]["sha256"])

    def delete(self, key: str) -> None:
        self.values.pop(key, None)

    def list(self, prefix: str, limit: int) -> tuple[ObjectMetadata, ...]:
        return tuple(
            item
            for key in sorted(self.values)
            if key.startswith(prefix)
            for item in (self.head(key),)
            if item is not None
        )[:limit]


def _engine() -> Any:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def attach_schema(dbapi_connection: Any, _: Any) -> None:
        dbapi_connection.execute("ATTACH DATABASE ':memory:' AS layer2_processing")

    PublicationBase.metadata.create_all(engine)
    QualityBase.metadata.create_all(engine)
    return engine


def _artifact_request(content: bytes) -> StageArtifactRequestV2:
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=UUID(int=51),
        artifact_kind="SEMANTIC_BATCH",
        artifact_version=1,
        checksum_sha256=sha256(content).hexdigest(),
    )
    return StageArtifactRequestV2(
        context=ProcessingContextV1(
            organization_id="org-a",
            execution_id=UUID(int=52),
            requested_at=datetime(2026, 11, 8, tzinfo=UTC),
            correlation=CorrelationContextV1(correlation_id=UUID(int=53)),
        ),
        artifact=artifact,
        provenance=ProvenanceReferenceV1(source_artifacts=(artifact,)),
        producer_module="L2-M06",
        media_type="application/json",
        size_bytes=len(content),
        idempotency_key=artifact_idempotency_key("org-a", artifact),
    )


def _quality_report(report_id: str = "report-1") -> QualityReportV1:
    ref = ExactRefV1(id="ref", version=1, checksum=ZERO)
    return QualityReportV1(
        report_id=report_id,
        organization_id="org-a",
        evaluation_id="evaluation-1",
        generation=1,
        target_set_ref=ref,
        rule_bundle_ref=ref,
        formula_ref=ref,
        rule_results_ref=PagedSetRefV1(set_id="rules", count=16, root=ZERO),
        per_dimension_scores={"VALIDITY_SCHEMA": 10000},
        machine_quality_score_bp=10000,
        adjudicated_quality_score_bp=None,
        decision="PASS",
        gate_reason_codes=("QUALITY_PASS",),
        evaluation_state="COMPLETE",
        report_checksum="1" * 64,
    )


def _setup() -> tuple[
    DurablePublicationService,
    Callable[[], UnitOfWork],
    ArtifactManifest,
    DurableFinalPublicationBridgeV3,
]:
    engine = _engine()
    sessions = sessionmaker(engine, expire_on_commit=False)

    def uow_factory() -> UnitOfWork:
        return cast(UnitOfWork, SqlAlchemyUnitOfWork(sessions))

    objects = MemoryObjects()
    artifacts = DurableArtifactService(
        SqlArtifactCatalog(lambda: Session(engine)),
        objects,
        EnvelopeCipher(b"p" * 32, "test-kek-v1"),
        completed_modules=frozenset(f"L2-M0{index}" for index in range(1, 9)),
    )
    content = b'{"accepted":true}'
    staged = artifacts.stage(_artifact_request(content), content)
    committed = artifacts.commit("org-a", artifacts.verify("org-a", staged.catalog_id).catalog_id)
    entry = ArtifactEntry(
        "semantic-logical",
        str(committed.artifact.artifact_id),
        committed.artifact.artifact_version,
        "SEMANTIC",
        committed.plaintext_checksum,
        committed.plaintext_size,
        "L2-M06",
        True,
        committed.catalog_id,
        committed.retention_class,
        ("evidence-1",),
        ("source-1",),
    )
    manifest = ArtifactManifest(
        "manifest-1",
        "logical-manifest",
        1,
        "org-a",
        str(UUID(int=54)),
        1,
        "scope-1",
        (ArtifactGroup("SEMANTIC", True, True, (entry,), "semantic-applicable"),),
        (),
        "report-1",
        "2" * 64,
        "COMPLETE",
        workflow_snapshot_id="snapshot-1",
        input_root="3" * 64,
        policy_root="4" * 64,
    )

    def entries_reader(
        request: FinalPublicationCommitRequestV3,
    ) -> tuple[FinalPublicationArtifactV3, ...]:
        return (
            FinalPublicationArtifactV3(
                committed.catalog_id,
                str(committed.artifact.artifact_id),
                committed.artifact.artifact_version,
                committed.plaintext_checksum,
                committed.plaintext_size,
                committed.retention_class,
            ),
        )

    bridge = DurableFinalPublicationBridgeV3(
        artifacts, entries_reader, environment_kind="DEVELOPMENT"
    )
    with uow_factory() as uow:
        uow.quality_review.save_report("org-a", "report-1", _quality_report())
        uow.commit()
    return DurablePublicationService(uow_factory, bridge), uow_factory, manifest, bridge


def test_required_set_is_visible_only_after_exact_durable_receipts_and_revoke_denies() -> None:
    service, uow_factory, manifest, bridge = _setup()
    intent = service.prepare(manifest)
    assert service.visible_manifest("org-a", "scope-1") is None

    published = service.publish(
        "org-a", intent.publication_key, active_generation=1, cancelled=False
    )
    assert published.lifecycle == ManifestLifecycle.PUBLISHED
    assert service.visible_manifest("org-a", "scope-1") == published
    assert service.published_binding("org-a", manifest.manifest_id) is not None
    assert (
        service.publish("org-a", intent.publication_key, active_generation=1, cancelled=False)
        == published
    )
    with uow_factory() as uow:
        assert len(uow.publication.list_receipts("org-a", intent.publication_key)) == 1
        completion = tuple(
            item
            for item in uow.messaging.list_pending("org-a")
            if item.event_type == "layer2.publication.completed.v1"
        )
        assert len(completion) == 1 and completion[0].payload is not None
        completion_contract = M08FinalCompletionV2.model_validate(completion[0].payload)

    class Authority:
        def read_published_binding(self, organization_id: str, manifest_id: str) -> Any:
            return service.published_binding(organization_id, manifest_id)

    projection = consume_completion(
        M08RunProjection(manifest.root_run_id, manifest.generation),
        "org-a",
        completion_contract,
        Authority(),
    )
    assert projection.publication_state == "SUCCEEDED"
    assert projection.manifest_id == manifest.manifest_id

    revoked = service.revoke(
        "org-a",
        manifest.manifest_id,
        expected_version=1,
        actor_role="DATA_STEWARD",
        reason_code="SECURITY_INCIDENT",
        incident_ref="incident-1",
        idempotency_key="revoke-1",
    )
    assert revoked.lifecycle == ManifestLifecycle.REVOKED
    assert service.visible_manifest("org-a", "scope-1") is None
    assert service.published_binding("org-a", manifest.manifest_id) is None
    assert bridge.lifecycle[-1].action == "REVOKE"


def test_wrong_required_artifact_never_creates_published_head() -> None:
    service, uow_factory, manifest, _ = _setup()
    broken_entry = manifest.groups[0].entries[0]
    broken = replace(
        manifest,
        manifest_id="manifest-broken",
        groups=(
            ArtifactGroup(
                "SEMANTIC",
                True,
                True,
                (replace(broken_entry, checksum="f" * 64),),
                "semantic-applicable",
            ),
        ),
    )
    intent = service.prepare(broken)
    with pytest.raises(ValueError, match="entry set mismatch"):
        service.publish("org-a", intent.publication_key, active_generation=1, cancelled=False)
    with uow_factory() as uow:
        assert uow.publication.get_head("org-a", broken.scope_key) is None
        stored = uow.publication.get_manifest("org-a", broken.manifest_id)
        assert stored is not None and stored.lifecycle == ManifestLifecycle.COMMITTING
