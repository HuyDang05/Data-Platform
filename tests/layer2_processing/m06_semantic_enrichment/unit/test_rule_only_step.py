"""End-to-end RULE_ONLY M06 step over real M04 outputs and the durable M05 V2 graph."""

from __future__ import annotations

from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

import pytest

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    ProcessingStepCommandV1,
    WorkflowContextV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchPageV1,
    NormalizationBatchReferenceV1,
    NormalizedArtifactV1,
    OutputKind,
)
from data_platform.layer2_processing.m05_entity_resolution.application.commands.seal_batch import (
    SealBatch,
)
from data_platform.layer2_processing.m05_entity_resolution.application.runtime_engine import (
    ResolutionRuntimeResult,
)
from data_platform.layer2_processing.m05_entity_resolution.composition import (
    EntityResolutionRuntime,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import (
    DecideEntityReviewRequestV1,
    EntityResolutionBatchPageV1,
    EntityReviewAction,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.composition import (
    SemanticEnrichmentRuntime,
    build_semantic_enrichment_runtime,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.unit_of_work import (
    InMemorySemanticUnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.policy_registry import (
    InMemoryPolicyRegistry,
    seed_development_semantic_registry,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.upstream import (
    EntityPublicAdapter,
    NormalizationV1Bridge,
)
from data_platform.layer2_processing.wiring.executors import SemanticEnrichmentStepExecutor
from tests.layer2_processing.m05_entity_resolution.unit.test_typed_resolution import (
    ORG,
    document,
    record,
    runtime,
)

NOW = datetime(2026, 11, 17, 9, 0, tzinfo=UTC)


class _M04:
    """Sealed V1 normalization batches served through the public V1 reader shape."""

    def __init__(self) -> None:
        self.batches: dict[UUID, tuple[str, tuple[Any, ...]]] = {}

    def add(self, name: str, outputs: tuple[Any, ...]) -> ImmutableArtifactReferenceV1:
        batch_id = uuid5(UUID(int=7), f"m04:{name}")
        root = f"{abs(hash(name)) % 10**60:064d}"
        self.batches[batch_id] = (root, outputs)
        return ImmutableArtifactReferenceV1(
            artifact_id=batch_id,
            artifact_kind="NORMALIZATION_BATCH",
            artifact_version=1,
            checksum_sha256=root,
        )

    def resolve(self, request: Any) -> NormalizationBatchReferenceV1:
        root, outputs = self.batches[request.artifact.artifact_id]
        kind = (
            OutputKind.NORMALIZED_ARTIFACT
            if outputs and isinstance(outputs[0], NormalizedArtifactV1)
            else OutputKind.NORMALIZED_RECORD
        )
        return NormalizationBatchReferenceV1(
            organization_id=ORG,
            batch_id=request.artifact.artifact_id,
            output_kind=kind,
            output_count=len(outputs),
            root_checksum=root,
            terminal_checkpoint_id=UUID(int=99),
        )

    def read(self, request: Any) -> NormalizationBatchPageV1:
        root, outputs = self.batches[request.batch_id]
        return NormalizationBatchPageV1(
            organization_id=ORG,
            batch_id=request.batch_id,
            root_checksum=root,
            outputs=outputs,
            next_cursor=None,
            page_checksum="0" * 64,
        )


def _seal(
    resolution: EntityResolutionRuntime, name: str, result: ResolutionRuntimeResult
) -> ImmutableArtifactReferenceV1:
    batch_id = uuid5(UUID(int=8), f"m05:{name}")
    batch = SealBatch()(
        ORG,
        batch_id,
        uuid5(UUID(int=9), name),
        tuple(item.decision_checksum for item in result.decisions),
        tuple(item.snapshot_checksum for item in result.snapshots),
        tuple(item.relation_checksum for item in result.relations),
    )
    with resolution.uow_factory() as uow:
        uow.store.put_batch(batch)
        uow.store.put_page(
            EntityResolutionBatchPageV1(
                organization_id=ORG,
                batch_id=batch_id,
                root_checksum=batch.root_checksum,
                decisions=result.decisions,
                snapshots=result.snapshots,
                relations=result.relations,
                next_cursor=None,
                page_checksum="0" * 64,
            ),
            cursor=None,
        )
        uow.commit()
    return ImmutableArtifactReferenceV1(
        artifact_id=batch_id,
        artifact_kind="ENTITY_RESOLUTION_BATCH",
        artifact_version=1,
        checksum_sha256=batch.root_checksum,
    )


def _command(
    name: str, inputs: tuple[ImmutableArtifactReferenceV1, ...], effect: str
) -> ProcessingStepCommandV1:
    return ProcessingStepCommandV1(
        command_id=uuid5(UUID(int=11), f"{name}:{effect}"),
        target_module="L2-M06",
        operation="EXTRACT_SEMANTICS",
        context=WorkflowContextV1(
            organization_id=ORG,
            run_id=UUID(int=1),
            step_run_id=uuid5(UUID(int=12), name),
            snapshot_id=UUID(int=3),
            snapshot_checksum="a" * 64,
            policy_id="thesis-m01-m06-v1",
            policy_version="1.0",
            deadline_at=NOW + timedelta(hours=12),
            correlation=CorrelationV1(correlation_id=UUID(int=4), causation_id=UUID(int=5)),
        ),
        attempt=1,
        max_attempts=3,
        fencing_token=1,
        lease_expires_at=NOW + timedelta(minutes=15),
        idempotency_key=f"{abs(hash(name + effect)) % 10**60:064d}",
        semantic_effect_key=f"{abs(hash(effect + name)) % 10**60:064d}",
        source_handoff=None,
        input_artifacts=inputs,
        checkpoint=None,
    )


class _World:
    def __init__(self) -> None:
        self.resolution = runtime()
        self.m04 = _M04()
        self.registry = InMemoryPolicyRegistry()
        seed_development_semantic_registry(self.registry, ORG)
        self.semantic: SemanticEnrichmentRuntime = build_semantic_enrichment_runtime(
            uow_factory=InMemorySemanticUnitOfWorkFactory(),
            normalization=NormalizationV1Bridge(self.m04.resolve, self.m04.read),
            registry=self.registry,
            entities=EntityPublicAdapter(self.resolution.reader_v2),
            clock=lambda: NOW,
        )
        self.executor = SemanticEnrichmentStepExecutor(self.semantic, self.registry)
        self.inputs: dict[str, tuple[ImmutableArtifactReferenceV1, ...]] = {}

    def resolve(self, name: str, outputs: tuple[Any, ...]) -> ResolutionRuntimeResult:
        result = self.resolution.engine.execute(outputs, "f" * 64)
        self.inputs[name] = (self.m04.add(name, outputs), _seal(self.resolution, name, result))
        return result

    def run(self, name: str, effect: str = "first") -> Any:
        return self.executor(_command(name, self.inputs[name], effect))

    def artifacts(self) -> list[dict[str, Any]]:
        with self.semantic.uow_factory() as uow:
            rows = uow.store.list_collection("artifacts", ORG, limit=100_000)
        return [row.artifact.model_dump(mode="json") for row in rows]

    def payload(self, artifact: dict[str, Any]) -> Any:
        with self.semantic.uow_factory() as uow:
            stored = uow.store.get("payloads", ORG, artifact["payload"]["payload_checksum"])
        return stored["value"]


@pytest.fixture
def world() -> _World:
    item = _World()
    item.resolve(
        "customers",
        (
            record("channel_customers", customer_code="QH-CUST-000001", phone="+8490000001"),
            record("channel_customers", customer_code="QH-CUST-000001", phone="+8490000001"),
            record("channel_customers", customer_code="QH-CUST-000002", phone="+8490000002"),
        ),
    )
    item.resolve(
        "orders",
        (
            record("orders", order_id="QH-ORD-0000001", customer_code="QH-CUST-000001"),
            record("orders", order_id="QH-ORD-0000009", phone="+8490000002"),
        ),
    )
    item.resolve(
        "tickets",
        (
            record(
                "tickets",
                ticket_id="QH-TKT-0000001",
                customer_code="QH-CUST-000001",
                order_refs=["QH-ORD-0000001"],
                priority="HIGH",
                created_at="2026-09-06T13:21:56Z",
                first_response_at="2026-09-06T15:21:56Z",
            ),
            record(
                "tickets",
                ticket_id="QH-TKT-0000002",
                customer_code="QH-CUST-000002",
                priority="LOW",
                created_at="2026-09-06T00:00:00Z",
                first_response_at="2026-09-08T00:00:00Z",
            ),
        ),
    )
    item.resolve(
        "document",
        (
            document(
                "Ngày 04/09/2026, kế toán đối soát tiếp nhận hồ sơ QH-TKT-2026-000009 do khách",
                "QH-CUST-000001 liên hệ về đơn QH-ORD-2026-000009 trên QH-Market-A.",
                "Khách cho biết hàng nhận đúng mã nhưng cần đổi sang cỡ khác theo",
                "QH-RET-2026-v1. Điều này chưa đủ cơ sở để đóng hồ sơ.",
            ),
        ),
    )
    return item


def _by_key(artifacts: list[dict[str, Any]], prefix: str) -> list[dict[str, Any]]:
    return [item for item in artifacts if item["semantic_key"].startswith(prefix)]


def test_document_step_separates_exact_facts_from_heuristics(world: _World) -> None:
    status = world.run("document")

    assert status.state == "SUCCEEDED"
    assert status.output_artifacts[0].artifact_kind == "SEMANTIC_BATCH"
    artifacts = world.artifacts()
    (doc_type,) = _by_key(artifacts, "document.type")
    assert world.payload(doc_type) == {"value": "CASE_NOTE", "processors": ["RULE"]}
    assert doc_type["disposition"]["state"] == "ACCEPTED"
    (topic,) = _by_key(artifacts, "document.topic.")
    assert world.payload(topic)["value"] == "SIZE_EXCHANGE"
    assert topic["disposition"]["state"] == "REVIEW_REQUIRED"
    assert topic["confidence"]["decision_score_bp"] <= 8999
    (claim,) = _by_key(artifacts, "document.claim.")
    assert (claim["predicate"], claim["polarity"]) == ("CASE_CLOSABLE", "NEGATIVE")
    assert claim["disposition"]["state"] == "REVIEW_REQUIRED"
    (policy,) = _by_key(artifacts, "document.policy_reference.")
    assert policy["relation_type"] == "MENTIONS_POLICY"
    assert policy["object_subject"]["reference"]["object_id"] == "QH-RET-2026-v1"
    assert policy["disposition"]["state"] == "ACCEPTED"
    mentions = _by_key(artifacts, "document.mention.")
    # QH-ORD-2026-000009 reaches QH-ORD-0000009 through the M05 identifier alias;
    # QH-TKT-2026-000009 has no ticket of record and stays unlinked.
    assert Counter(item["link_state"] for item in mentions) == {"LINKED": 2, "UNLINKED": 1}
    linked = sorted(item["mention_type"] for item in mentions if item["link_state"] == "LINKED")
    assert linked == ["CUSTOMER_REFERENCE", "ORDER_REFERENCE"]
    assert all(
        item["linked_entity"]["owner"] == "L2-M05"
        for item in mentions
        if item["link_state"] == "LINKED"
    )
    assert [item["relation_type"] for item in _by_key(artifacts, "relation.")] == [
        "MENTIONS",
        "MENTIONS",
    ]


def test_ticket_step_derives_sla_under_the_pinned_policy(world: _World) -> None:
    world.run("tickets")

    artifacts = world.artifacts()
    minutes = sorted(
        world.payload(item) for item in _by_key(artifacts, "ticket.first_response_minutes")
    )
    assert minutes == [120, 2880]
    conclusions = Counter(
        item["conclusion_code"] for item in _by_key(artifacts, "ticket.first_response_sla")
    )
    assert conclusions == {"WITHIN_SLA": 1, "BREACHED": 1}
    assessment = _by_key(artifacts, "ticket.first_response_sla")[0]
    assert assessment["policy_refs"][0]["kind"] == "POLICY_BUNDLE"
    assert assessment["fact_refs"][0]["owner"] == "L2-M06"
    assert Counter(item["relation_type"] for item in _by_key(artifacts, "relation.")) == {
        "RAISED_BY": 2,
        "CONCERNS_ORDER": 1,
    }
    assert {item["disposition"]["state"] for item in artifacts} == {"ACCEPTED"}


def test_customer_counts_see_relations_written_by_later_steps_and_reviews(world: _World) -> None:
    def counts() -> dict[tuple[str, str], int]:
        result: dict[tuple[str, str], int] = {}
        heads = {}
        with world.semantic.uow_factory() as uow:
            heads = {
                row["logical_id"]: row
                for row in uow.store.list_collection("artifact_heads", ORG, limit=100_000)
            }
            rows = uow.store.get_many(
                "artifacts", ORG, tuple(row["artifact_id"] for row in heads.values())
            )
        for body in rows.values():
            artifact = body.artifact
            if artifact.semantic_key.startswith("customer."):
                result[(artifact.subject.reference.object_id, artifact.semantic_key)] = (
                    world.payload(artifact.model_dump(mode="json"))
                )
        return result

    world.run("customers")
    before = counts()
    assert sorted(value for (_, key), value in before.items() if key == "customer.order_count") == [
        0,
        1,
    ]
    assert sorted(
        value for (_, key), value in before.items() if key == "customer.document_mention_count"
    ) == [0, 1]

    # Approve the guest-order review (same phone): the customer now PLACED it.
    with world.resolution.uow_factory() as uow:
        (requirement,) = uow.store.list_collection("review_requirements", ORG, limit=10)
    assert world.resolution.decide_review is not None
    world.resolution.decide_review(
        DecideEntityReviewRequestV1(
            organization_id=ORG,
            review_requirement_id=requirement.review_requirement_id,
            action=EntityReviewAction.APPROVE,
            actor_id="reviewer",
        )
    )
    result = world.run("customers", effect="second")

    after = counts()
    assert sorted(value for (_, key), value in after.items() if key == "customer.order_count") == [
        1,
        1,
    ]
    # Only the changed count got a new artifact version.
    assert result is not None
    with world.semantic.uow_factory() as uow:
        versions = [
            row["version"]
            for row in uow.store.list_collection("artifact_heads", ORG, limit=100_000)
            if row["semantic_key"] == "customer.order_count"
        ]
    assert sorted(versions) == [1, 2]


def test_redelivery_is_idempotent_and_reuses_unchanged_artifacts(world: _World) -> None:
    first = world.run("document")
    again = world.run("document")
    rerun = world.run("document", effect="replay")

    assert first.output_artifacts == again.output_artifacts
    with world.semantic.uow_factory() as uow:
        effects = uow.store.list_collection("effects", ORG, limit=10)
    summaries = [item["summary"] for item in effects]
    assert sorted(item["new_artifact_versions"] for item in summaries) == [
        0,
        summaries[0]["artifacts"]
        if summaries[0]["new_artifact_versions"]
        else summaries[1]["artifacts"],
    ]
    assert rerun.output_artifacts[0].checksum_sha256 == first.output_artifacts[0].checksum_sha256


def test_v2_reader_pages_are_graph_closed_and_lookup_is_exact(world: _World) -> None:
    _, entity_batch = world.inputs["orders"]
    assert world.resolution.reader_v2 is not None
    request = EntityResolutionBatchReadRequestV2(
        organization_id=ORG,
        consumer_module="L2-M06",
        batch_id=entity_batch.artifact_id,
        batch_version=1,
        root_checksum=entity_batch.checksum_sha256,
    )
    reference = world.resolution.reader_v2.resolve(request)
    page = world.resolution.reader_v2.read_page(request)

    types = Counter(item.entity_type.value for item in page.snapshots)
    # Two orders of the batch, plus the customer and ticket around them.
    assert types["ORDER"] == 2 and types["CUSTOMER"] >= 1 and types["TICKET_COMPLAINT"] == 1
    # The PDF mention of QH-ORD-2026-000009 (alias of QH-ORD-0000009) touches an order.
    assert {item.relation_type.value for item in page.relations} == {
        "PLACED",
        "CONCERNS_ORDER",
        "MENTIONS",
    }
    assert reference.snapshot_count == len(page.snapshots)
    assert all(item.normalized_output.owner == "L2-M04" for item in page.members)


def test_unapproved_configuration_blocks_the_step(world: _World) -> None:
    empty = InMemoryPolicyRegistry()
    executor = SemanticEnrichmentStepExecutor(world.semantic, empty)
    with pytest.raises(ValueError, match="L2-M06-CONFIGURATION-NOT-APPROVED"):
        executor(_command("document", world.inputs["document"], "blocked"))


def test_heads_index_subject_and_object_for_profile_reads(world: _World) -> None:
    world.run("tickets")

    with world.semantic.uow_factory() as uow:
        heads = list(uow.store.list_collection("artifact_heads", ORG, limit=100_000))
    rows = [row.model_dump() if hasattr(row, "model_dump") else dict(row) for row in heads]
    assert rows and all(row.get("subject_id") and row.get("source_batch_id") for row in rows)
    relations = [row for row in rows if str(row["semantic_key"]).startswith("relation.")]
    assert relations and all(row.get("object_id") for row in relations)
