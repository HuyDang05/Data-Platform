"""Protocol-only future M04 consumer; it does not claim M04 completion."""

from data_platform.layer2.database_api_mcp_ingestion.public.v1 import (
    RawEnvelopeBatchReaderV1,
    RawEnvelopeBatchReadRequestV1,
    RawEnvelopeBatchV1,
)


def consume_reference(
    reader: RawEnvelopeBatchReaderV1,
    request: RawEnvelopeBatchReadRequestV1,
) -> RawEnvelopeBatchV1:
    return reader.read_batch(request)


__all__ = ["consume_reference"]
