"""Adapter from the M02 reader port to Layer 1's public v2 reader."""

from collections.abc import Callable

from data_platform.layer1_integration.contracts.v1 import (
    AdapterPinV1,
    AssetReadDenied,
    ConnectorReadReferenceV1,
    PublishedAssetV1,
    PublishedStructuredAssetReaderV2,
    StructuredAssetReadRequestV2,
)
from data_platform.layer2_processing.m02_ingestion.domain import (
    IngestionPolicy,
    SourceBinding,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    BindingError,
    CursorError,
    PayloadLimitError,
    PermissionDeniedError,
    ReferenceInactiveError,
    SourceUnavailableError,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.bson_codec import (
    decode_document,
)
from data_platform.layer2_processing.m02_ingestion.ports.asset_reader import (
    StructuredPage,
    StructuredPageRecord,
)


class Layer1StructuredReaderAdapter:
    def __init__(
        self,
        reader: PublishedStructuredAssetReaderV2,
        resolve_handoff: Callable[
            [SourceBinding], tuple[ConnectorReadReferenceV1, PublishedAssetV1]
        ],
    ) -> None:
        self._reader = reader
        self._resolve = resolve_handoff

    def read_page(
        self,
        binding: SourceBinding,
        policy: IngestionPolicy,
        *,
        cursor: str | None,
    ) -> StructuredPage:
        reference, asset = self._resolve(binding)
        request = StructuredAssetReadRequestV2(
            organization_id=binding.organization_id,
            source_id=binding.source_id,
            config_version_id=binding.config_version_id,
            manifest_id=binding.manifest_id,
            manifest_version=binding.manifest_version,
            reference_id=binding.reference_id,
            asset_id=binding.asset_id,
            adapter_pin=AdapterPinV1(
                key=binding.adapter.key,
                version=binding.adapter.version,
                checksum=binding.adapter.checksum,
            ),
            cursor=cursor,
            max_records=policy.max_records,
            max_raw_bytes=policy.max_raw_bytes,
            read_policy_version=policy.version,
            ordering_version="MONGODB_ID_ASC_SIMPLE_V1",
            observation_mode="BATCH_OBSERVED",
        )
        try:
            batch = self._reader.read_structured_batch_v2(request, reference, asset)
        except AssetReadDenied as error:
            raise _translate_reader_error(error) from error
        return StructuredPage(
            batch.batch_id,
            tuple(
                StructuredPageRecord(
                    record.ordinal,
                    decode_document(record.raw_bson),
                    record.raw_bson_size,
                    record.record_checksum,
                )
                for record in batch.records
            ),
            batch.raw_bson_bytes,
            batch.next_cursor,
            batch.checkpoint,
            batch.observation.observed_at,
            batch.observation.mode,
            batch.observation.boundary,
            batch.checksum,
            batch.complete,
        )


def _translate_reader_error(error: AssetReadDenied) -> Exception:
    if error.code in {"L1-ASSET-REFERENCE-INACTIVE", "L1-ASSET-REFERENCE-EXPIRED"}:
        return ReferenceInactiveError()
    if error.code == "L1-ASSET-CURSOR-INVALID":
        return CursorError()
    if error.code == "L1-ASSET-PERMISSION-DENIED":
        return PermissionDeniedError()
    if error.code in {"L1-ASSET-TIMEOUT", "L1-ASSET-SOURCE-UNAVAILABLE"}:
        return SourceUnavailableError(
            "L2-M02-SOURCE-TIMEOUT"
            if error.code == "L1-ASSET-TIMEOUT"
            else "L2-M02-SOURCE-UNAVAILABLE"
        )
    if error.code in {"L1-ASSET-RECORD-TOO-LARGE", "L1-ASSET-PAGE-BYTES-EXCEEDED"}:
        return PayloadLimitError()
    if error.code == "L1-ASSET-ID-TYPE-MISMATCH":
        return BindingError("L2-M02-ID-TYPE-MISMATCH")
    return BindingError("L2-M02-BINDING-MISMATCH")


__all__ = ["Layer1StructuredReaderAdapter"]
