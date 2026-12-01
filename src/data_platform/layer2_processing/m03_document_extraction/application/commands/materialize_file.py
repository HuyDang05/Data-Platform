"""Bounded, reauthorized range materialization with immutable raw seal."""

from __future__ import annotations

import hashlib

from data_platform.layer1_integration.contracts.v1 import ByteRangeV1
from data_platform.layer1_integration.contracts.v2 import FileAssetReadRequestV2
from data_platform.layer2_processing.m03_document_extraction.application.models import VerifiedFile
from data_platform.layer2_processing.m03_document_extraction.domain import (
    ExtractionPolicy,
    RawFileReceipt,
)
from data_platform.layer2_processing.m03_document_extraction.ports import (
    ExtractionContentStore,
    PublishedFileAssetReaderV2,
)


class MaterializeFile:
    def __init__(self, reader: PublishedFileAssetReaderV2, content: ExtractionContentStore) -> None:
        self._reader = reader
        self._content = content

    def __call__(self, request: FileAssetReadRequestV2, policy: ExtractionPolicy) -> VerifiedFile:
        open_request = request.model_copy(update={"byte_range": None})
        handle = self._reader.open_file_v2(open_request)
        snapshot = handle.descriptor.snapshot
        if snapshot.size > policy.max_file_bytes:
            raise ValueError("L2-M03-LIMIT-EXCEEDED")
        content_key = f"raw/{handle.descriptor.immutable_binding_digest}"
        staged = self._content.stage(request.organization_id, "RAW", content_key)
        receipt = RawFileReceipt(
            immutable_binding_digest=handle.descriptor.immutable_binding_digest,
            expected_size=snapshot.size,
        )
        if staged.sealed:
            if staged.size_bytes != snapshot.size:
                raise ValueError("L2-M03-FILE-CHANGED")
            with self._content.open(request.organization_id, content_key) as stream:
                sealed_body = stream.read()
            checksum = hashlib.sha256(sealed_body).hexdigest()
            if checksum != staged.checksum_sha256:
                raise ValueError("L2-M03-FILE-CHANGED")
            receipt = receipt.append(0, sealed_body, checksum).seal(sealed_body)
            return VerifiedFile(
                handle=handle,
                receipt=receipt,
                raw_reference=f"m03-raw://{checksum}",
                content_key=content_key,
            )
        body = bytearray()
        while receipt.next_offset < receipt.expected_size:
            end = min(receipt.next_offset + policy.range_bytes, receipt.expected_size)
            ranged = request.model_copy(
                update={"byte_range": ByteRangeV1(start=receipt.next_offset, end_exclusive=end)}
            )
            chunk = self._reader.read_file_chunk_v2(ranged, handle)
            if chunk.handle_id != handle.handle_id:
                raise ValueError("L2-M03-BINDING-MISMATCH")
            decoded = bytes(chunk.content)
            receipt = receipt.append(chunk.byte_range.start, decoded, chunk.checksum_sha256)
            body.extend(decoded)
            self._content.append(request.organization_id, content_key, decoded)
        receipt = receipt.seal(bytes(body))
        sealed = self._content.seal(request.organization_id, content_key)
        if sealed.checksum_sha256 != receipt.sealed_sha256:
            raise ValueError("L2-M03-FILE-CHANGED")
        return VerifiedFile(
            handle=handle,
            receipt=receipt,
            raw_reference=f"m03-raw://{receipt.sealed_sha256}",
            content_key=content_key,
        )


__all__ = ["MaterializeFile"]
