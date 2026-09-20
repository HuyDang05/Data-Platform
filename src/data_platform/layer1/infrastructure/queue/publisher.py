"""Reference-only Layer 1 Celery operation publisher."""

from __future__ import annotations

from celery import Celery

from data_platform.layer1.application.ports.operation_publisher import (
    DispatchOutcome,
    OperationPublication,
)
from data_platform.layer1.contracts.operations import Layer1OperationTaskV1
from data_platform.layer1.contracts.v4.index import Layer1OperationTaskV2
from data_platform.layer1.contracts.v5.classification import Layer1OperationTaskV3
from data_platform.layer1.domain.classification import ClassificationMode
from data_platform.layer1.domain.operation import OperationType, as_legacy_operation
from data_platform.shared.kernel.clock import Clock

OPERATION_TASK_NAME = "data_platform.layer1.operation"


class CeleryOperationPublisher:
    def __init__(self, app: Celery, clock: Clock) -> None:
        self._app = app
        self._clock = clock

    def publish(self, publication: OperationPublication) -> DispatchOutcome:
        run = publication.run
        if run.operation_type is OperationType.CLASSIFY_ASSET:
            if (
                publication.asset_id is None
                or publication.asset_version is None
                or publication.classification_mode is None
                or publication.classification_policy_version is None
                or publication.input_fingerprint is None
            ):
                raise ValueError(
                    "classify_asset publication requires asset, mode, policy, fingerprint"
                )
            message: Layer1OperationTaskV1 | Layer1OperationTaskV2 | Layer1OperationTaskV3 = (
                Layer1OperationTaskV3(
                    schema_version="3.0",
                    producer="data-platform-api",
                    operation="classify_asset",
                    run_id=run.id,
                    source_id=run.source_id,
                    asset_id=publication.asset_id,
                    asset_version=publication.asset_version,
                    classification_mode=ClassificationMode(publication.classification_mode),
                    classification_policy_version=publication.classification_policy_version,
                    context_package_id=publication.context_package_id,
                    input_fingerprint=publication.input_fingerprint,
                    configuration_version=run.configuration_version,
                    environment_id=publication.environment_id,
                    tenant_id=run.tenant_id,
                    correlation_id=run.correlation_id,
                    idempotency_key=publication.idempotency_key,
                    request_checksum=run.request_fingerprint,
                    published_at=self._clock.now(),
                    deadline_at=run.deadline_at,
                )
            )
        elif run.operation_type is OperationType.INDEX_DOCUMENT:
            if (
                publication.document_asset_id is None
                or publication.document_asset_version is None
                or publication.content_checksum is None
                or publication.indexing_policy_version is None
            ):
                raise ValueError("index_document publication requires asset, checksum, and policy")
            message = Layer1OperationTaskV2(
                schema_version="2.0",
                producer="data-platform-api",
                operation="index_document",
                run_id=run.id,
                source_id=run.source_id,
                document_asset_id=publication.document_asset_id,
                document_asset_version=publication.document_asset_version,
                content_checksum=publication.content_checksum,
                indexing_policy_version=publication.indexing_policy_version,
                configuration_version=run.configuration_version,
                environment_id=publication.environment_id,
                tenant_id=run.tenant_id,
                correlation_id=run.correlation_id,
                idempotency_key=publication.idempotency_key,
                request_checksum=run.request_fingerprint,
                published_at=self._clock.now(),
                deadline_at=run.deadline_at,
            )
        else:
            message = Layer1OperationTaskV1(
                schema_version="1.0",
                producer="data-platform-api",
                operation=as_legacy_operation(run.operation_type),
                run_id=run.id,
                source_id=run.source_id,
                configuration_version=run.configuration_version,
                scope_version=run.scope_version,
                environment_id=publication.environment_id,
                tenant_id=run.tenant_id,
                correlation_id=run.correlation_id,
                idempotency_key=publication.idempotency_key,
                request_checksum=run.request_fingerprint,
                published_at=self._clock.now(),
                deadline_at=run.deadline_at,
            )
        try:
            self._app.send_task(
                OPERATION_TASK_NAME,
                args=[message.model_dump(mode="json")],
                task_id=str(run.id),
                ignore_result=True,
                retry=False,
            )
        except Exception:
            return DispatchOutcome(confirmed=False, attempts=1)
        return DispatchOutcome(confirmed=True, attempts=1)
