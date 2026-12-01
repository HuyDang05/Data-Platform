"""Authorized committed-batch retrieval through M02-owned ports."""

import hashlib
import json
from typing import cast

from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    IngestionError,
)
from data_platform.layer2_processing.m02_ingestion.ports import (
    RawContentStore,
    UnitOfWorkFactory,
)
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchV1,
    RawEnvelopeV1,
)


class ReadRawBatch:
    def __init__(self, uow_factory: UnitOfWorkFactory, content: RawContentStore) -> None:
        self._uow_factory = uow_factory
        self._content = content

    def __call__(self, request: RawEnvelopeBatchReadRequestV1) -> RawEnvelopeBatchV1:
        with self._uow_factory() as uow:
            receipt = uow.store.get_batch_by_artifact(request.organization_id, request.artifact_id)
            if receipt is None or not receipt.visible:
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
            binding = uow.store.get_binding(request.organization_id, receipt.session_id)
            if binding is None or (
                binding.manifest_id != request.manifest_id
                or binding.manifest_version != request.manifest_version
                or binding.asset_id != request.asset_id
                or receipt.content_checksum != request.artifact_checksum
                or request.artifact_version != 1
            ):
                raise IngestionError("L2-M02-NOT-FOUND", "NON_RETRYABLE")
        with self._content.open(request.organization_id, receipt.content_key) as stream:
            content = stream.read()
        if hashlib.sha256(content).hexdigest() != receipt.content_checksum:
            raise IngestionError("L2-M02-CONTENT-CHECKSUM-MISMATCH", "QUARANTINED")
        value = json.loads(content)
        records = cast(list[object], value["records"])
        return RawEnvelopeBatchV1(
            artifact_id=request.artifact_id,
            checksum_sha256=receipt.content_checksum,
            envelopes=tuple(RawEnvelopeV1.model_validate(item) for item in records),
        )


__all__ = ["ReadRawBatch"]
