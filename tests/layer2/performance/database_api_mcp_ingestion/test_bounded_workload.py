import time

import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain import (
    BsonValue,
    IngestionPolicy,
    document,
)
from data_platform.layer2.database_api_mcp_ingestion.domain.canonicalization import (
    canonical_batch_bytes,
)


@pytest.mark.unit
def test_one_thousand_small_records_remain_within_hard_bounds() -> None:
    policy = IngestionPolicy(max_records=1000, max_raw_bytes=16 * 1024 * 1024)
    records = tuple(
        document((("_id", BsonValue("STRING", f"C-{index:04d}")),))
        for index in range(policy.max_records)
    )
    started = time.perf_counter()
    payload = canonical_batch_bytes(records)
    elapsed = time.perf_counter() - started
    assert len(records) == 1000 and len(payload) < policy.max_batch_bytes
    assert elapsed < 30


@pytest.mark.unit
def test_declared_8_16_24_32_mib_limits_are_ordered() -> None:
    policy = IngestionPolicy()
    assert policy.max_raw_bytes == 8 * 1024 * 1024
    assert policy.max_raw_bytes <= 16 * 1024 * 1024
    assert policy.max_envelope_bytes == 24 * 1024 * 1024
    assert policy.max_batch_bytes == 32 * 1024 * 1024
