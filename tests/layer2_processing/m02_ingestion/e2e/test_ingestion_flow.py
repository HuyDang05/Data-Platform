from pathlib import Path

import pytest

from data_platform.layer2_processing.m02_ingestion.application import (
    ConsumeStep,
    IngestNextBatch,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.content import (
    LocalRawContentStore,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2_processing.m02_ingestion.infrastructure.policy_catalog import (
    StaticIngestionPolicyCatalog,
)
from tests.layer2_processing.fixtures.m02_ingestion.builders import (
    FakeReader,
    FixedClock,
    SequentialIds,
    command,
    page,
)


@pytest.mark.e2e
def test_local_m01_m02_reference_path_and_redelivery(tmp_path: Path) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    consume = ConsumeStep(uow, FixedClock(), ids)
    message = command()
    receipts = [consume(message) for _ in range(100)]
    assert len({item.session_id for item in receipts}) == 1
    reader = FakeReader([page()])
    result = IngestNextBatch(
        uow,
        reader,
        LocalRawContentStore(tmp_path),
        StaticIngestionPolicyCatalog(),
        FixedClock(),
        ids,
    )("acme-data", receipts[0].session_id)
    assert result.terminal and len(uow.store.batches) == 1
    assert all(b"raw_document" not in payload for payload in uow.store.outbox)
