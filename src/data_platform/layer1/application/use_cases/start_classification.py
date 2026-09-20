"""Start an asynchronous CLASSIFY_ASSET run against an existing catalog asset."""

from __future__ import annotations

import hashlib
import json
from datetime import timedelta
from uuid import UUID

from data_platform.layer1.application.ports.catalog import CatalogRepository
from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
    OperationPublisher,
)
from data_platform.layer1.contracts.errors import (
    ClassificationContractError,
    Layer1V5ErrorCode,
    ResourceNotFoundError,
)
from data_platform.layer1.contracts.v5.classification import (
    ClassificationRunAccepted,
    StartClassificationRequest,
)
from data_platform.layer1.domain.classification import (
    ClassificationMode,
    ClassificationStage,
    ComponentVersionSet,
    classification_input_fingerprint,
    create_classification_run,
)
from data_platform.layer1.domain.metadata import CanonicalMetadata, CanonicalMetadataLike
from data_platform.layer1.domain.operation import (
    OperationRequest,
    OperationRun,
    OperationType,
    classify_asset_request_fingerprint,
)
from data_platform.layer1.domain.rules import RULE_VERSION
from data_platform.shared.contracts.access import AccessContext
from data_platform.shared.kernel.clock import Clock

POLICY_VERSION = "classification-policy-f005-v1"
GLOSSARY_VERSION = "glossary-f005-v1"
PROMPT_VERSION = "prompt-classify-f005.v1"
OUTPUT_SCHEMA_VERSION = "classification-output-f005.v1"


def schema_fingerprint_for(metadata: CanonicalMetadataLike) -> str:
    if isinstance(metadata, CanonicalMetadata):
        payload = [
            {"name": field.name, "type": field.source_datatype, "comment": field.comment}
            for field in metadata.fields
        ]
    else:
        payload = [{"kind": type(metadata).__name__}]
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def default_component_versions(
    *, context_package_id: UUID | None = None
) -> ComponentVersionSet:
    return ComponentVersionSet(
        rule_version=RULE_VERSION,
        glossary_version=GLOSSARY_VERSION,
        context_package_id=context_package_id,
        context_fingerprint=None,
        prompt_template_version=PROMPT_VERSION,
        output_schema_version=OUTPUT_SCHEMA_VERSION,
        llm_provider_profile=None,
        llm_model_version=None,
    )


class StartClassification:
    def __init__(
        self,
        repository: CatalogRepository,
        publisher: OperationPublisher,
        clock: Clock,
        *,
        deadline_seconds: int = 120,
    ) -> None:
        self._repository = repository
        self._publisher = publisher
        self._clock = clock
        self._deadline = timedelta(seconds=deadline_seconds)

    def execute(
        self,
        asset_id: UUID,
        body: StartClassificationRequest,
        *,
        idempotency_key: str,
        context: AccessContext,
    ) -> ClassificationRunAccepted:
        if body.policy_version != POLICY_VERSION:
            raise ClassificationContractError(
                Layer1V5ErrorCode.CONTRACT_VERSION_UNSUPPORTED,
                "Unsupported classification policy version",
            )
        if (
            body.classification_mode is ClassificationMode.RULE_ONLY
            and body.context_package_id is not None
        ):
            raise ClassificationContractError(
                Layer1V5ErrorCode.CLASSIFICATION_INPUT_INVALID,
                "RULE_ONLY must not attach a ContextPackage",
            )
        now = self._clock.now()
        with self._repository.transaction() as unit:
            asset = unit.get_asset(context.tenant_id, asset_id)
            if asset is None:
                raise ResourceNotFoundError("Asset not found")
            version = unit.load_asset_version_number(
                context.tenant_id, asset.id, body.asset_version
            )
            if version is None:
                raise ClassificationContractError(
                    Layer1V5ErrorCode.ASSET_VERSION_NOT_FOUND,
                    "Requested asset version was not found",
                )
            source = unit.lock_source(context.tenant_id, asset.source_id)
            if source is None:
                raise ResourceNotFoundError("Source not found")
            versions = default_component_versions(context_package_id=body.context_package_id)
            input_fp = classification_input_fingerprint(
                asset_id=asset.id,
                asset_version=body.asset_version,
                mode=body.classification_mode,
                schema_fingerprint=schema_fingerprint_for(version.canonical_metadata),
                profile_fingerprint="0" * 64,
                glossary_version=versions.glossary_version,
                context_fingerprint=None,
                rule_version=versions.rule_version,
                policy_version=body.policy_version,
                prompt_template_version=versions.prompt_template_version,
                output_schema_version=versions.output_schema_version,
                llm_model_version=None,
            )
            request_fp = classify_asset_request_fingerprint(
                tenant_id=context.tenant_id,
                asset_id=asset.id,
                asset_version=body.asset_version,
                classification_mode=body.classification_mode.value,
                policy_version=body.policy_version,
                input_fingerprint=input_fp,
            )
            existing_request = unit.get_operation_request(
                context.tenant_id,
                source.id,
                OperationType.CLASSIFY_ASSET,
                idempotency_key,
            )
            if existing_request is not None:
                if existing_request.request_fingerprint != request_fp:
                    raise ClassificationContractError(
                        Layer1V5ErrorCode.CLASSIFICATION_INPUT_VERSION_CONFLICT,
                        "Idempotency key was used for different classification input",
                    )
                stored = unit.load_classification_run(context.tenant_id, existing_request.run_id)
                stage = stored.stage if stored is not None else ClassificationStage.QUEUED
                return ClassificationRunAccepted(
                    run_id=existing_request.run_id, reused=True, stage=stage
                )
            active = unit.find_active_operation(
                context.tenant_id, source.id, OperationType.CLASSIFY_ASSET
            )
            if active is not None:
                stored = unit.load_classification_run(context.tenant_id, active.id)
                if stored is not None and stored.input_fingerprint == input_fp:
                    alias = OperationRequest(
                        tenant_id=context.tenant_id,
                        source_id=source.id,
                        operation_type=OperationType.CLASSIFY_ASSET,
                        idempotency_key=idempotency_key,
                        request_fingerprint=request_fp,
                        run_id=active.id,
                        created_at=now,
                    )
                    unit.add_operation_request(alias)
                    return ClassificationRunAccepted(
                        run_id=active.id, reused=True, stage=stored.stage
                    )
                raise ClassificationContractError(
                    Layer1V5ErrorCode.CLASSIFICATION_INPUT_VERSION_CONFLICT,
                    "An active classification already exists for this source",
                )
            run = OperationRun.queued(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.CLASSIFY_ASSET,
                configuration_version=source.current_configuration_version,
                scope_version=None,
                correlation_id=context.correlation_id,
                created_at=now,
                deadline_at=now + self._deadline,
                request_fingerprint=request_fp,
            )
            classification = create_classification_run(
                tenant_id=context.tenant_id,
                source_id=source.id,
                asset_id=asset.id,
                asset_version=body.asset_version,
                mode=body.classification_mode,
                policy_version=body.policy_version,
                initiated_by=context.actor_id,
                idempotency_key=idempotency_key,
                versions=versions,
                now=now,
                run_id=run.id,
                schema_fingerprint=schema_fingerprint_for(version.canonical_metadata),
                profile_fingerprint="0" * 64,
            )
            request = OperationRequest(
                tenant_id=context.tenant_id,
                source_id=source.id,
                operation_type=OperationType.CLASSIFY_ASSET,
                idempotency_key=idempotency_key,
                request_fingerprint=request_fp,
                run_id=run.id,
                created_at=now,
            )
            unit.add_operation(request, run)
            unit.persist_classification_run(classification)

        try:
            outcome = self._publisher.publish(
                OperationPublication(
                    run=run,
                    environment_id=context.environment_id,
                    idempotency_key=idempotency_key,
                    asset_id=asset.id,
                    asset_version=body.asset_version,
                    classification_mode=body.classification_mode.value,
                    classification_policy_version=body.policy_version,
                    context_package_id=body.context_package_id,
                    input_fingerprint=input_fp,
                )
            )
        except Exception:
            outcome = DispatchOutcome(confirmed=False, attempts=1)
        with self._repository.transaction() as unit:
            unit.record_dispatch(
                context.tenant_id,
                run.id,
                confirmed=outcome.confirmed,
                attempts=outcome.attempts,
                now=self._clock.now(),
            )
        return ClassificationRunAccepted(
            run_id=run.id, reused=False, stage=ClassificationStage.QUEUED
        )
