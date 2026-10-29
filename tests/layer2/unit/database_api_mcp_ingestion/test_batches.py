from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer2.database_api_mcp_ingestion.domain import (
    BatchReceipt,
    CompletePage,
    IngestionPolicy,
)
from data_platform.layer2.database_api_mcp_ingestion.domain.errors import (
    BindingError,
    PartialBatchError,
    PayloadLimitError,
)


@pytest.mark.unit
def test_complete_page_obeys_count_and_byte_bounds() -> None:
    page = CompletePage("a" * 64, 100, 2, None, "b" * 64, datetime.now(UTC))
    page.validate(max_records=2, max_raw_bytes=100)
    with pytest.raises(PayloadLimitError):
        page.validate(max_records=1, max_raw_bytes=100)
    with pytest.raises(PartialBatchError):
        CompletePage("a", 1, 1, None, "b", datetime.now(UTC), False).validate(
            max_records=1, max_raw_bytes=1
        )


@pytest.mark.unit
def test_receipt_is_visible_only_after_commit_and_policy_forbids_query_expansion() -> None:
    now = datetime.now(UTC)
    receipt = BatchReceipt(
        "org",
        uuid4(),
        uuid4(),
        1,
        "a",
        "b",
        "c",
        "d",
        "e",
        "f",
        "M02-RAW-BATCH-1",
        1,
        10,
        20,
        now,
        now,
        now,
    )
    assert not receipt.visible and receipt.commit(at=now).visible
    with pytest.raises(BindingError):
        IngestionPolicy(filter_digest="CALLER_FILTER")
