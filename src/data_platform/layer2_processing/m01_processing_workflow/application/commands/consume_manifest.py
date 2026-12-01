"""Transactional canonical manifest intake."""

from __future__ import annotations

from hashlib import sha256

from data_platform.layer1_integration.contracts.v1 import EventEnvelopeV1
from data_platform.layer2_processing.m01_processing_workflow.application.models import (
    InboxRecord,
    IntakeBundle,
)
from data_platform.layer2_processing.m01_processing_workflow.domain import (
    ProcessingRun,
    StepRun,
    build_snapshot,
    semantic_effect_key,
    semantic_intake_key,
)
from data_platform.layer2_processing.m01_processing_workflow.domain.errors import QuarantineError
from data_platform.layer2_processing.m01_processing_workflow.domain.intake import (
    validate_manifest_event,
)
from data_platform.layer2_processing.m01_processing_workflow.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
    WorkflowPolicyResolver,
)
from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    CorrelationV1,
    ManifestIntakeReceiptV1,
)


class ConsumeManifest:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        policies: WorkflowPolicyResolver,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._uow_factory, self._policies, self._clock, self._ids = (
            uow_factory,
            policies,
            clock,
            ids,
        )

    def __call__(self, event: EventEnvelopeV1) -> ManifestIntakeReceiptV1:
        now = self._clock.now()
        digest = sha256(event.model_dump_json(exclude_none=False).encode()).hexdigest()
        with self._uow_factory() as uow:
            prior = uow.store.get_inbox(event.organization_id, event.event_id)
            if prior is not None:
                if prior.payload_digest != digest:
                    raise QuarantineError("L2-M01-EVENT-ID-CONFLICT")
                uow.store.record_redelivery(event.organization_id, event.event_id)
                uow.commit()
                return prior.receipt.model_copy(update={"outcome": "DUPLICATE"})
            try:
                payload = validate_manifest_event(event, now=now)
            except QuarantineError as error:
                key = sha256(("quarantine:" + digest).encode()).hexdigest()
                receipt = ManifestIntakeReceiptV1(
                    receipt_id=self._ids.new(),
                    organization_id=event.organization_id,
                    event_id=event.event_id,
                    semantic_intake_key=key,
                    outcome="QUARANTINED",
                    processing_run_id=None,
                    reason_code=error.code,
                    received_at=now,
                    correlation=CorrelationV1(
                        correlation_id=event.correlation_id, causation_id=event.causation_id
                    ),
                )
                uow.store.add_intake(
                    IntakeBundle(
                        InboxRecord(event.organization_id, event.event_id, digest, key, receipt),
                        None,
                        None,
                    )
                )
                uow.commit()
                return receipt
            manifest = payload.manifest
            key = semantic_intake_key(
                contract_major=1,
                organization_id=event.organization_id,
                source_id=manifest.source_id,
                config_version_id=manifest.config_version_id,
                manifest_id=manifest.manifest_id,
                manifest_version=manifest.manifest_version,
            )
            original = uow.store.get_original(event.organization_id, key)
            if original is not None:
                receipt = ManifestIntakeReceiptV1(
                    receipt_id=self._ids.new(),
                    organization_id=event.organization_id,
                    event_id=event.event_id,
                    semantic_intake_key=key,
                    outcome="DUPLICATE",
                    processing_run_id=original.run_id,
                    reason_code=None,
                    received_at=now,
                    correlation=CorrelationV1(
                        correlation_id=event.correlation_id, causation_id=event.causation_id
                    ),
                )
                uow.store.add_intake(
                    IntakeBundle(
                        InboxRecord(event.organization_id, event.event_id, digest, key, receipt),
                        None,
                        None,
                    )
                )
                uow.commit()
                return receipt
            policy = self._policies.resolve(event.organization_id)
            snapshot = build_snapshot(
                snapshot_id=self._ids.new(),
                assets=payload.published_assets,
                read_reference=payload.read_reference,
                policy=policy,
                started_at=now,
            )
            run_id = self._ids.new()
            run = ProcessingRun(
                run_id,
                event.organization_id,
                key,
                snapshot.snapshot_id,
                snapshot.checksum,
                "PLANNED",
                1,
                run_id,
                None,
                snapshot.deadline_at,
                correlation_id=event.correlation_id,
                causation_id=event.event_id,
            )
            steps = tuple(
                StepRun(
                    self._ids.new(),
                    run_id,
                    node.node_key,
                    semantic_effect_key=semantic_effect_key(
                        semantic_key=key,
                        snapshot_checksum=snapshot.checksum,
                        node_key=node.node_key,
                        execution_id=run_id,
                    ),
                )
                for node in snapshot.nodes
            )
            receipt = ManifestIntakeReceiptV1(
                receipt_id=self._ids.new(),
                organization_id=event.organization_id,
                event_id=event.event_id,
                semantic_intake_key=key,
                outcome="ACCEPTED",
                processing_run_id=run_id,
                reason_code=None,
                received_at=now,
                correlation=CorrelationV1(
                    correlation_id=event.correlation_id, causation_id=event.causation_id
                ),
            )
            uow.store.add_intake(
                IntakeBundle(
                    InboxRecord(event.organization_id, event.event_id, digest, key, receipt),
                    run,
                    snapshot,
                    steps,
                )
            )
            uow.commit()
            return receipt


__all__ = ["ConsumeManifest"]
