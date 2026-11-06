from contextlib import AbstractContextManager
from datetime import UTC, datetime
from typing import Any, Self
from uuid import UUID, uuid4

from data_platform.layer2.cleaning_normalization.public.v2 import (
    NormalizationBatchReferenceV2,
    OutputKindCountV2,
)
from data_platform.layer2.processing_workflow.public.v2 import (
    ExactRefV1,
    InputRole,
    ModuleInputBundleV1,
    RoleBoundRefV1,
)
from data_platform.layer2.semantic_enrichment.application.commands.compute_assessment import (
    ComputeAssessment,
)
from data_platform.layer2.semantic_enrichment.application.commands.consume_step import (
    ConsumeSemanticStep,
)
from data_platform.layer2.semantic_enrichment.application.commands.extract_next_unit import (
    ExtractNextUnit,
)
from data_platform.layer2.semantic_enrichment.application.commands.resolve_input import ResolveInput
from data_platform.layer2.semantic_enrichment.application.commands.seal_batch import SealBatch
from data_platform.layer2.semantic_enrichment.application.models import CandidateProposal
from data_platform.layer2.semantic_enrichment.domain.conditions import (
    Condition,
    ConditionOperator,
    TruthValue,
)
from data_platform.layer2.semantic_enrichment.domain.confidence import Confidence
from data_platform.layer2.semantic_enrichment.domain.subjects import (
    ExactSubject,
    SemanticValue,
    SubjectKind,
    ValueState,
)
from data_platform.layer2.semantic_enrichment.ports.policies import (
    ModelProfile,
    RegistryBinding,
)
from data_platform.layer2.semantic_enrichment.public.v1 import (
    ExactSemanticArtifactRefV1,
    SemanticArtifactKind,
    SemanticExecutionMode,
    SemanticStepCommandV1,
)

SHA = "a" * 64


def _ref(role: InputRole, object_id: str, owner: str) -> RoleBoundRefV1:
    return RoleBoundRefV1(
        role=role,
        reference=ExactRefV1(
            owner=owner,
            kind=role.value,
            organization_id="org-1",
            object_id=object_id,
            version=1,
            schema_name=f"test.{role.value.lower()}",
            schema_version="1.0",
            checksum=SHA,
        ),
    )


def _bundle() -> ModuleInputBundleV1:
    batch_id = str(uuid4())
    return ModuleInputBundleV1(
        organization_id="org-1",
        run_id=uuid4(),
        step_id=uuid4(),
        generation=0,
        snapshot_id=uuid4(),
        inputs=(
            _ref(InputRole.NORMALIZATION_BATCH, batch_id, "L2-M04"),
            _ref(InputRole.CONTEXT_SET, "context-1", "L2-M01"),
            _ref(InputRole.POLICY_BUNDLE, "policy-1", "L2-M06"),
            _ref(InputRole.SCHEMA_ASSIGNMENT, "schema-1", "L2-M06"),
        ),
        context_root=SHA,
        policy_root=SHA,
        input_root=SHA,
    )


class _Normalization:
    def resolve(self, request: Any) -> NormalizationBatchReferenceV2:
        return NormalizationBatchReferenceV2(
            organization_id=request.organization_id,
            batch_id=request.batch_id,
            batch_version=request.batch_version,
            output_count=1,
            counts=(OutputKindCountV2(output_kind="NORMALIZED_RECORD", count=1),),
            root_checksum=request.root_checksum,
            terminal_checkpoint=ExactRefV1(
                owner="L2-M04",
                kind="CHECKPOINT",
                organization_id=request.organization_id,
                object_id="checkpoint-1",
                version=1,
                schema_name="normalization.checkpoint",
                schema_version="2.0",
                checksum=SHA,
            ),
        )

    def read_page(self, request: Any) -> Any:
        raise AssertionError("not used")


class _Entities:
    def resolve(self, request: Any) -> Any:
        raise AssertionError("not used")

    def read_page(self, request: Any) -> Any:
        raise AssertionError("not used")

    def lookup_exact(self, request: Any) -> Any:
        raise AssertionError("not used")


class _Registry:
    def _binding(self, organization_id: str, checksum: str) -> RegistryBinding:
        return RegistryBinding(organization_id, "binding", 1, checksum, "APPROVED")

    def resolve_context(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._binding(organization_id, checksum)

    def resolve_policy(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._binding(organization_id, checksum)

    def resolve_schema(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._binding(organization_id, checksum)

    def resolve_calibration(self, organization_id: str, checksum: str) -> RegistryBinding:
        return self._binding(organization_id, checksum)

    def resolve_profile(self, organization_id: str, checksum: str) -> ModelProfile:
        raise AssertionError("rule-only does not resolve a model profile")


class _Store:
    def __init__(self) -> None:
        self.values: dict[tuple[str, str, str], Any] = {}

    def get(self, collection: str, organization_id: str, object_id: str) -> Any | None:
        return self.values.get((collection, organization_id, object_id))

    def append(self, collection: str, organization_id: str, object_id: str, value: Any) -> None:
        key = (collection, organization_id, object_id)
        if key in self.values:
            raise ValueError("append-only conflict")
        self.values[key] = value


class _Uow(AbstractContextManager["_Uow"]):
    def __init__(self, store: _Store) -> None:
        self.store = store
        self.committed = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def commit(self) -> None:
        self.committed = True


def test_resolve_consume_extract_assess_and_seal_rule_only() -> None:
    bundle = _bundle()
    resolved = ResolveInput(_Normalization(), _Entities(), _Registry())(
        bundle, SemanticExecutionMode.RULE_ONLY
    )
    assert resolved.normalization.state == "SEALED"
    store = _Store()
    consume = ConsumeSemanticStep(lambda: _Uow(store))
    command = SemanticStepCommandV1(
        command_id=uuid4(),
        input_bundle=bundle,
        mode=SemanticExecutionMode.RULE_ONLY,
        fencing_token=1,
        idempotency_key=SHA,
        effect_key=SHA,
        deadline_at=datetime.now(UTC),
    )
    assert consume(command).state == "CREATED"
    assert consume(command).state == "CREATED"
    candidate = CandidateProposal(
        "candidate-1",
        ExactSubject("org-1", SubjectKind.RECORD, "record-1", 1, SHA),
        "customer.email",
        "customer",
        "EMAIL",
        SemanticValue(ValueState.MISSING),
        (),
        Confidence(),
        "RULE",
    )
    candidates, budget, model = ExtractNextUnit()(SemanticExecutionMode.RULE_ONLY, (candidate,))
    assert candidates == (candidate,)
    assert budget.journey_calls == 0
    assert model is None
    assessment = ComputeAssessment()(
        assessment_id="assessment-1",
        fact_ids=("fact-1",),
        policy_ids=("policy-1",),
        condition=Condition(
            ConditionOperator.ATOM,
            TruthValue.UNKNOWN,
            expression_code="inspection_present",
        ),
        true_conclusion="ELIGIBLE",
        false_conclusion="INELIGIBLE",
        unknown_conclusion="INSPECTION_REQUIRED",
    )
    assert assessment.conclusion_code == "INSPECTION_REQUIRED"
    reference = ExactSemanticArtifactRefV1(
        organization_id="org-1",
        artifact_id="artifact-1",
        logical_id="logical-1",
        version=1,
        artifact_kind=SemanticArtifactKind.ENRICHMENT_VALUE,
        checksum=SHA,
        disposition="ACCEPTED",
    )
    batch = SealBatch()(
        organization_id="org-1",
        batch_id="batch-1",
        run_id=UUID(str(bundle.run_id)),
        step_id=UUID(str(bundle.step_id)),
        generation=0,
        input_root=SHA,
        context_root=SHA,
        policy_root=SHA,
        schema_root=SHA,
        profile_digest=None,
        pages=((reference,),),
        sealed_at=datetime.now(UTC),
    )
    assert batch.artifact_count == 1
    assert batch.counts.accepted == 1
