from uuid import UUID

import pytest

from data_platform.layer2_processing.m04_cleaning_normalization.application import (
    ReadNormalizedPage,
)
from data_platform.layer2_processing.m04_cleaning_normalization.domain import NormalizationError
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReadRequestV1,
)


def test_foreign_batch_identity_returns_non_disclosing_not_found() -> None:
    reader = ReadNormalizedPage(InMemoryUnitOfWorkFactory())
    request = NormalizationBatchReadRequestV1(
        organization_id="foreign",
        consumer_module="L2-M05",
        batch_id=UUID(int=1),
        root_checksum="a" * 64,
    )
    with pytest.raises(NormalizationError) as failure:
        reader(request)
    assert failure.value.code == "L2-M04-NOT-FOUND"
