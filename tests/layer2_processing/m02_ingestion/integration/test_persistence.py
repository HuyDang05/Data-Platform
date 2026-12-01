from dataclasses import replace
from pathlib import Path

import pytest

from data_platform.layer2_processing.m02_ingestion.application import (
    ConsumeStep,
    IngestNextBatch,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    ConflictError,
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


@pytest.mark.integration
def test_tenant_scope_and_session_compare_and_set(tmp_path: Path) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    intake = ConsumeStep(uow, FixedClock(), ids)(command())
    session = uow.store.get_session("acme-data", intake.session_id)
    assert session is not None and uow.store.get_session("foreign", intake.session_id) is None
    with pytest.raises(ConflictError):
        uow.store.save_session(replace(session, revision=2), expected_revision=9)
    IngestNextBatch(
        uow,
        FakeReader([page()]),
        LocalRawContentStore(tmp_path),
        StaticIngestionPolicyCatalog(),
        FixedClock(),
        ids,
    )("acme-data", intake.session_id)
    assert len(uow.store.batches) == 1 and len(uow.store.outbox) == 1
