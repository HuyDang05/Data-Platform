"""RULE_ONLY classification persist, version, and tenant isolation."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest

from data_platform.layer1.application.ports.operation_publisher import DispatchOutcome
from data_platform.layer1.application.use_cases.execute_classification import ExecuteClassification
from data_platform.layer1.application.use_cases.start_classification import (
    StartClassification,
    default_component_versions,
)
from data_platform.layer1.contracts.errors import ClassificationContractError, ResourceNotFoundError
from data_platform.layer1.contracts.v5.classification import (
    Layer1OperationTaskV3,
    StartClassificationRequest,
)
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    ClassificationRun,
    create_classification_run,
)
from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalDataType,
    CanonicalMetadata,
    DataAsset,
    DeclaredTypeIdentity,
    ExternalIdentity,
    MetadataVersion,
    ObservationStatus,
    SchemaField,
)
from data_platform.layer1.domain.operation import OperationRequest, OperationRun, OperationType
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import FixedClock

NOW = datetime(2026, 9, 20, 8, tzinfo=UTC)
TENANT = "synthetic-tenant"
SOURCE_ID = UUID("11111111-1111-4111-8111-111111111111")
TOKEN = UUID("22222222-2222-4222-8222-222222222222")


def _field(name: str, ordinal: int) -> SchemaField:
    return SchemaField(
        name=name,
        ordinal_position=ordinal,
        source_datatype="text",
        declared_type_identity=DeclaredTypeIdentity(schema_name="pg_catalog", type_name="text"),
        canonical_datatype=CanonicalDataType.STRING,
        nullable=True,
    )


def _asset(asset_id: UUID, tenant_id: str = TENANT) -> DataAsset:
    return DataAsset(
        id=asset_id,
        tenant_id=tenant_id,
        source_id=SOURCE_ID,
        external_identity=ExternalIdentity("CRM", "public", "customers"),
        external_identity_fingerprint="a" * 64,
        display_name="customers",
        asset_type=AssetType.TABLE,
        observation_status=ObservationStatus.ACTIVE,
        current_metadata_version_id=uuid4(),
        current_version_number=1,
        current_fingerprint="b" * 64,
        first_seen_at=NOW,
        last_observed_at=NOW,
        last_observed_run_id=uuid4(),
        row_version=1,
    )


def _version(
    asset_id: UUID,
    fields: tuple[str, ...],
    *,
    database: str = "CRM",
    object_name: str = "customers",
) -> MetadataVersion:
    metadata = CanonicalMetadata(
        asset_type=AssetType.TABLE,
        identity=ExternalIdentity(database, "public", object_name),
        object_comment=None,
        fields=tuple(_field(name, index) for index, name in enumerate(fields, start=1)),
        relationships=(),
    )
    return MetadataVersion(
        id=uuid4(),
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        version_number=1,
        fingerprint="c" * 64,
        predecessor_version_id=None,
        creating_run_id=uuid4(),
        canonical_metadata=metadata,
        structured_diff=(),
        observed_at=NOW,
        created_at=NOW,
    )


@dataclass
class _Source:
    id: UUID
    current_configuration_version: int = 1


@dataclass
class _Publisher:
    publications: list[object] = field(default_factory=list)

    def publish(self, publication: object) -> DispatchOutcome:
        self.publications.append(publication)
        return DispatchOutcome(confirmed=True, attempts=1)


@dataclass
class _Unit:
    assets: dict[UUID, DataAsset]
    versions: dict[tuple[UUID, int], MetadataVersion]
    source: _Source
    operations: dict[UUID, OperationRun] = field(default_factory=dict)
    classifications: dict[UUID, ClassificationRun] = field(default_factory=dict)
    signals: list[Mapping[str, object]] = field(default_factory=list)
    claims: list[Mapping[str, object]] = field(default_factory=list)
    evidence: list[Mapping[str, object]] = field(default_factory=list)
    proposals: dict[UUID, dict[str, object]] = field(default_factory=dict)
    glossary: list[Mapping[str, object]] = field(default_factory=list)
    packages: dict[UUID, Mapping[str, object]] = field(default_factory=dict)
    requests: dict[str, object] = field(default_factory=dict)
    completed: list[object] = field(default_factory=list)
    conflicts: list[Mapping[str, object]] = field(default_factory=list)
    verified: list[Mapping[str, object]] = field(default_factory=list)
    safety: Mapping[str, object] | None = None

    def get_asset(self, tenant_id: str, asset_id: UUID) -> DataAsset | None:
        asset = self.assets.get(asset_id)
        if asset is None or asset.tenant_id != tenant_id:
            return None
        return asset

    def load_asset_version_number(
        self, tenant_id: str, asset_id: UUID, version_number: int
    ) -> MetadataVersion | None:
        del tenant_id
        return self.versions.get((asset_id, version_number))

    def lock_source(self, tenant_id: str, source_id: UUID) -> _Source | None:
        del tenant_id
        return self.source if source_id == self.source.id else None

    def get_operation_request(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType, key: str
    ) -> object | None:
        del tenant_id, source_id, operation_type
        return self.requests.get(key)

    def find_active_operation(
        self, tenant_id: str, source_id: UUID, operation_type: OperationType
    ) -> OperationRun | None:
        del tenant_id, source_id, operation_type
        return None

    def add_operation(self, request: OperationRequest, run: OperationRun) -> None:
        self.requests[request.idempotency_key] = request
        self.operations[run.id] = run

    def add_operation_request(self, request: OperationRequest) -> None:
        self.requests[request.idempotency_key] = request

    def persist_classification_run(self, run: ClassificationRun) -> None:
        self.classifications[run.id] = run

    def load_classification_run(
        self, tenant_id: str, run_id: UUID
    ) -> ClassificationRun | None:
        run = self.classifications.get(run_id)
        if run is None or run.tenant_id != tenant_id:
            return None
        return run

    def persist_rule_signals(
        self, tenant_id: str, run_id: UUID, signals: Sequence[Mapping[str, object]]
    ) -> None:
        del tenant_id, run_id
        self.signals.extend(signals)

    def persist_semantic_claims(
        self, tenant_id: str, run_id: UUID, claims: Sequence[Mapping[str, object]]
    ) -> None:
        del tenant_id, run_id
        self.claims.extend(claims)

    def persist_evidence_links(
        self, tenant_id: str, links: Sequence[Mapping[str, object]]
    ) -> None:
        del tenant_id
        self.evidence.extend(links)

    def persist_annotation_proposal(self, proposal: Mapping[str, object]) -> None:
        self.proposals[UUID(str(proposal["run_id"]))] = dict(proposal)

    def persist_safety_decision(self, decision: Mapping[str, object]) -> None:
        self.safety = dict(decision)

    def persist_conflict_reports(
        self,
        tenant_id: str,
        run_id: UUID,
        reports: Sequence[Mapping[str, object]],
    ) -> None:
        del tenant_id, run_id
        self.conflicts.extend(reports)

    def list_verified_annotations(
        self, tenant_id: str, asset_id: UUID, asset_version: int
    ) -> Sequence[Mapping[str, object]]:
        del tenant_id, asset_id, asset_version
        return tuple(self.verified)

    def list_conflict_reports(
        self, tenant_id: str, run_id: UUID
    ) -> Sequence[Mapping[str, object]]:
        del tenant_id, run_id
        return tuple(self.conflicts)

    def persist_glossary_candidates(
        self,
        tenant_id: str,
        run_id: UUID,
        candidates: Sequence[Mapping[str, object]],
    ) -> None:
        del tenant_id, run_id
        self.glossary.extend(candidates)

    def get_context_package_payload(
        self, tenant_id: str, package_id: UUID
    ) -> Mapping[str, object] | None:
        del tenant_id
        return self.packages.get(package_id)

    def load_annotation_proposal(
        self, tenant_id: str, run_id: UUID
    ) -> Mapping[str, object] | None:
        del tenant_id
        return self.proposals.get(run_id)

    def load_safety_decision(
        self, tenant_id: str, run_id: UUID
    ) -> Mapping[str, object] | None:
        del tenant_id, run_id
        return self.safety

    def list_semantic_claims(
        self, tenant_id: str, run_id: UUID
    ) -> Sequence[Mapping[str, object]]:
        del tenant_id, run_id
        return tuple(self.claims)

    def list_evidence_links(
        self, tenant_id: str, run_id: UUID
    ) -> Sequence[object]:
        del tenant_id, run_id
        return ()

    def complete_classify_success(
        self,
        tenant_id: str,
        run_id: UUID,
        **kwargs: object,
    ) -> bool:
        self.completed.append(("success", run_id, kwargs.get("result")))
        del tenant_id
        return True

    def complete_classify_failure(
        self,
        tenant_id: str,
        run_id: UUID,
        **kwargs: object,
    ) -> bool:
        self.completed.append(("failure", run_id, kwargs.get("code")))
        del tenant_id
        return True

    def record_dispatch(self, tenant_id: str, run_id: UUID, **kwargs: object) -> None:
        del tenant_id, run_id, kwargs

    def get_operation(self, tenant_id: str, run_id: UUID) -> OperationRun | None:
        run = self.operations.get(run_id)
        if run is None or run.tenant_id != tenant_id:
            return None
        return run

    def request_cancel_operation(
        self, tenant_id: str, run_id: UUID, *, now: object
    ) -> OperationRun | None:
        run = self.get_operation(tenant_id, run_id)
        if run is None:
            return None
        updated = run.request_cancel(now=now)  # type: ignore[arg-type]
        self.operations[run_id] = updated
        return updated


class _Repo:
    def __init__(self, unit: _Unit) -> None:
        self.unit = unit

    @contextmanager
    def transaction(self) -> Iterator[_Unit]:
        yield self.unit


def _context(tenant_id: str = TENANT) -> AccessContext:
    return AccessContext(
        environment_id="f001-test",
        tenant_id=tenant_id,
        actor_id="local-developer",
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
    )


def _running(
    asset_id: UUID, classification: ClassificationRun
) -> tuple[OperationRun, Layer1OperationTaskV3]:
    queued = OperationRun.queued(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        operation_type=OperationType.CLASSIFY_ASSET,
        configuration_version=1,
        scope_version=None,
        correlation_id=UUID("33333333-3333-4333-8333-333333333333"),
        created_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
        run_id=classification.id,
        request_fingerprint="d" * 64,
    )
    run = queued.start(execution_token=TOKEN, now=NOW)
    message = Layer1OperationTaskV3(
        schema_version="3.0",
        producer="data-platform-api",
        operation="classify_asset",
        run_id=run.id,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        classification_mode=classification.mode,
        classification_policy_version="classification-policy-f005-v1",
        input_fingerprint=classification.input_fingerprint,
        configuration_version=1,
        environment_id="data-platform-dev",
        tenant_id=TENANT,
        correlation_id=run.correlation_id,
        idempotency_key="f005-classify-int-0001",
        request_checksum=run.request_fingerprint,
        published_at=NOW,
        deadline_at=NOW + timedelta(minutes=5),
    )
    return run, message


@pytest.mark.integration
def test_rule_only_persists_pii_signals_without_llm_method() -> None:
    asset_id = uuid4()
    version = _version(asset_id, ("email", "phone", "full_name"))
    classification = create_classification_run(
        tenant_id=TENANT,
        source_id=SOURCE_ID,
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-int-0001",
        versions=default_component_versions(),
        now=NOW,
        schema_fingerprint="e" * 64,
    )
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): version},
        _Source(SOURCE_ID),
        classifications={classification.id: classification},
    )
    run, message = _running(asset_id, classification)
    outcome = ExecuteClassification(_Repo(unit), FixedClock(NOW)).execute(run, message)
    assert outcome.status == "succeeded"
    assert unit.signals
    assert {item["target_field_path"] for item in unit.signals} >= {"email", "phone"}
    assert all(item["method"] == "RULE" for item in unit.claims)
    assert all(item["verification_status"] != "VERIFIED" for item in unit.claims)
    assert unit.proposals[classification.id]["state"] == "PROPOSED"


@pytest.mark.integration
def test_start_classification_rejects_unknown_tenant_asset() -> None:
    asset_id = uuid4()
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email",))},
        _Source(SOURCE_ID),
    )
    start = StartClassification(_Repo(unit), _Publisher(), FixedClock(NOW))
    with pytest.raises(ResourceNotFoundError):
        start.execute(
            asset_id,
            StartClassificationRequest(
                asset_version=1, classification_mode=ClassificationMode.RULE_ONLY
            ),
            idempotency_key="f005-classify-int-0002",
            context=_context("alternate-tenant"),
        )


@pytest.mark.integration
def test_start_classification_rejects_unknown_version() -> None:
    asset_id = uuid4()
    unit = _Unit({asset_id: _asset(asset_id)}, {}, _Source(SOURCE_ID))
    start = StartClassification(_Repo(unit), _Publisher(), FixedClock(NOW))
    with pytest.raises(ClassificationContractError, match="version"):
        start.execute(
            asset_id,
            StartClassificationRequest(
                asset_version=9, classification_mode=ClassificationMode.RULE_ONLY
            ),
            idempotency_key="f005-classify-int-0003",
            context=_context(),
        )
