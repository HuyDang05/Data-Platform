from pathlib import Path

import pytest

from data_platform.layer2_processing.m02_ingestion.application import (
    ConsumeStep,
    IngestNextBatch,
    ReadRawBatch,
)
from data_platform.layer2_processing.m02_ingestion.domain.errors import (
    IngestionError,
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
from data_platform.layer2_processing.m02_ingestion.public.v1 import (
    RawEnvelopeBatchReadRequestV1,
)
from tests.layer2_processing.fixtures.m02_ingestion.builders import (
    FakeReader,
    FixedClock,
    SequentialIds,
    command,
    page,
)


@pytest.mark.security
def test_foreign_organization_cannot_read_committed_batch(tmp_path: Path) -> None:
    uow = InMemoryUnitOfWorkFactory()
    ids = SequentialIds()
    intake = ConsumeStep(uow, FixedClock(), ids)(command())
    content = LocalRawContentStore(tmp_path)
    result = IngestNextBatch(
        uow,
        FakeReader([page()]),
        content,
        StaticIngestionPolicyCatalog(),
        FixedClock(),
        ids,
    )("acme-data", intake.session_id)
    receipt = uow.store.get_batch_by_artifact("acme-data", result.artifact_id)
    binding = uow.store.get_binding("acme-data", intake.session_id)
    assert receipt is not None and binding is not None
    request = RawEnvelopeBatchReadRequestV1(
        organization_id="foreign",
        artifact_id=result.artifact_id,
        artifact_checksum=receipt.content_checksum,
        manifest_id=binding.manifest_id,
        manifest_version=binding.manifest_version,
        asset_id=binding.asset_id,
    )
    with pytest.raises(IngestionError, match="NOT-FOUND"):
        ReadRawBatch(uow, content)(request)
