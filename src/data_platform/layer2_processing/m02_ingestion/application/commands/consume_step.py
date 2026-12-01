"""Transactional M01 command intake and semantic dedupe."""

import hashlib
import json

from data_platform.layer2_processing.m01_processing_workflow.public.v1 import (
    ProcessingStepCommandV1,
)
from data_platform.layer2_processing.m02_ingestion.application.models import (
    IntakeResult,
)
from data_platform.layer2_processing.m02_ingestion.domain import (
    AdapterBinding,
    IngestionSession,
    SourceBinding,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    BindingError,
    ConflictError,
    IngestionRouteNotImplemented,
)
from data_platform.layer2_processing.m02_ingestion.ports import (
    Clock,
    IdGenerator,
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m02_ingestion.ports.persistence import (
    CommandReceipt,
)
from data_platform.layer2_processing.m02_ingestion.public.v1.capabilities import (
    CapabilityStatus,
    capability_for_data_kind,
)


class ConsumeStep:
    def __init__(self, uow_factory: UnitOfWorkFactory, clock: Clock, ids: IdGenerator) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        self._ids = ids

    def __call__(self, command: ProcessingStepCommandV1) -> IntakeResult:
        if command.target_module != "L2-M02" or command.operation != "INGEST_RECORDS":
            raise BindingError("L2-M02-COMMAND-UNSUPPORTED")
        if command.source_handoff is None:
            raise BindingError()
        capability = capability_for_data_kind(command.source_handoff.published_asset.data_kind)
        if capability is None or capability.status is not CapabilityStatus.IMPLEMENTED:
            # Deliberately precedes credential resolution, provider I/O and
            # ingestion session creation.
            raise IngestionRouteNotImplemented()
        now = self._clock.now()
        if now >= command.context.deadline_at or now >= command.lease_expires_at:
            raise BindingError("L2-M02-DEADLINE-EXCEEDED")
        handoff = command.source_handoff
        reference, asset = handoff.read_reference, handoff.published_asset
        binding = SourceBinding(
            organization_id=command.context.organization_id,
            source_id=asset.source_id,
            config_version_id=asset.config_version_id,
            manifest_id=asset.manifest_id,
            manifest_version=asset.manifest_version,
            reference_id=reference.reference_id,
            asset_id=asset.asset_id,
            adapter=AdapterBinding(
                asset.adapter_pin.key,
                asset.adapter_pin.version,
                asset.adapter_pin.checksum,
            ),
            provider_asset_id=asset.provider_asset_id,
            provider_version=asset.provider_version,
            data_kind=asset.data_kind,
        )
        binding.require_mongodb()
        if not (
            reference.organization_id == binding.organization_id == asset.organization_id
            and reference.source_id == binding.source_id
            and reference.config_version_id == binding.config_version_id
            and reference.manifest_id == binding.manifest_id
            and reference.manifest_version == binding.manifest_version
            and reference.adapter_pin == asset.adapter_pin
        ):
            raise BindingError()
        digest = hashlib.sha256(
            json.dumps(
                command.model_dump(mode="json"),
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        with self._uow_factory() as uow:
            prior = uow.store.get_command(binding.organization_id, command.command_id)
            if prior is not None:
                if prior.command_digest != digest:
                    raise ConflictError("L2-M02-COMMAND-ID-CONFLICT")
                updated = uow.store.record_redelivery(prior)
                uow.commit()
                return IntakeResult(updated.session_id, True, updated.delivery_count)
            existing = uow.store.get_session_by_effect(
                binding.organization_id, command.semantic_effect_key, binding.digest()
            )
            session_id = existing.session_id if existing is not None else self._ids.new()
            if existing is None:
                session = IngestionSession(
                    organization_id=binding.organization_id,
                    session_id=session_id,
                    run_id=command.context.run_id,
                    step_run_id=command.context.step_run_id,
                    snapshot_id=command.context.snapshot_id,
                    command_id=command.command_id,
                    semantic_effect_key=command.semantic_effect_key,
                    source_binding_digest=binding.digest(),
                    read_policy_version=command.context.policy_version,
                    ordering_version="MONGODB_ID_ASC_SIMPLE_V1",
                    bson_format_version="M02-TYPED-BSON-1",
                    deadline_at=command.context.deadline_at,
                    current_fencing_token=command.fencing_token,
                )
                uow.store.add_session(session, binding)
            elif command.fencing_token < existing.current_fencing_token:
                raise ConflictError("L2-M02-STALE-FENCE")
            receipt = CommandReceipt(
                binding.organization_id,
                command.command_id,
                digest,
                command.semantic_effect_key,
                session_id,
                1,
                now,
            )
            uow.store.add_command(receipt)
            uow.commit()
            return IntakeResult(session_id, existing is not None, 1)


__all__ = ["ConsumeStep"]
