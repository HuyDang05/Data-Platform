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


class FailOnceStore(LocalRawContentStore):
    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.failed = False

    def stage(self, organization_id: str, content_key: str, content: bytes):  # noqa: ANN201
        staged = super().stage(organization_id, content_key, content)
        if not self.failed:
            self.failed = True
            raise RuntimeError("injected after stage before SQL")
        return staged


@pytest.mark.e2e
def test_crash_after_stage_reuses_content_and_commits_one_effect(tmp_path: Path) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    intake = ConsumeStep(uow, FixedClock(), ids)(command())
    content = FailOnceStore(tmp_path)
    ingest = IngestNextBatch(
        uow,
        FakeReader([page(), page()]),
        content,
        StaticIngestionPolicyCatalog(),
        FixedClock(),
        ids,
    )
    with pytest.raises(RuntimeError, match="injected"):
        ingest("acme-data", intake.session_id)
    result = ingest("acme-data", intake.session_id)
    assert result.terminal
    assert len(uow.store.batches) == len(uow.store.checkpoints) == 1
