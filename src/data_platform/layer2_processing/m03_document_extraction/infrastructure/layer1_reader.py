"""M03 adapter over the public Layer 1 file-reader v2 protocol."""

from data_platform.layer1_integration.contracts.v2 import (
    FileAssetReadRequestV2,
    FileByteChunkV2,
    FileReadHandleV2,
    PublishedFileAssetReaderV2,
)


class Layer1FileReaderAdapter:
    def __init__(self, reader: PublishedFileAssetReaderV2) -> None:
        self._reader = reader

    def open_file_v2(self, request: FileAssetReadRequestV2) -> FileReadHandleV2:
        return self._reader.open_file_v2(request)

    def read_file_chunk_v2(
        self, request: FileAssetReadRequestV2, handle: FileReadHandleV2
    ) -> FileByteChunkV2:
        return self._reader.read_file_chunk_v2(request, handle)


__all__ = ["Layer1FileReaderAdapter"]
