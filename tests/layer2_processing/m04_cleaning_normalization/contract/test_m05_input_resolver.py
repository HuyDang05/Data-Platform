from uuid import UUID

import pytest

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.application import (
    ResolveNormalizationBatchReference,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.repositories import (
    InMemoryNormalizationStore,
)
from data_platform.layer2_processing.m04_cleaning_normalization.infrastructure.db.unit_of_work import (
    InMemoryUnitOfWorkFactory,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
    OutputKind,
)


def test_m05_resolves_only_the_exact_terminal_m04_batch() -> None:
    store = InMemoryNormalizationStore()
    batch_id = UUID(int=51)
    reference = NormalizationBatchReferenceV1(
        organization_id="org-a",
        batch_id=batch_id,
        output_kind=OutputKind.NORMALIZED_RECORD,
        output_count=3,
        root_checksum="a" * 64,
        terminal_checkpoint_id=UUID(int=52),
    )
    store.batches[("org-a", batch_id)] = reference
    resolve = ResolveNormalizationBatchReference(InMemoryUnitOfWorkFactory(store))
    artifact = ImmutableArtifactReferenceV1(
        artifact_id=batch_id,
        artifact_kind="NORMALIZATION_BATCH",
        artifact_version=1,
        checksum_sha256="a" * 64,
    )

    assert (
        resolve(NormalizationBatchResolveRequestV1(organization_id="org-a", artifact=artifact))
        == reference
    )

    for mutation in (
        {"organization_id": "org-b", "artifact": artifact},
        {
            "organization_id": "org-a",
            "artifact": artifact.model_copy(update={"checksum_sha256": "b" * 64}),
        },
        {
            "organization_id": "org-a",
            "artifact": artifact.model_copy(update={"artifact_kind": "OTHER"}),
        },
    ):
        with pytest.raises(ValueError, match="L2-M04-NOT-FOUND"):
            resolve(NormalizationBatchResolveRequestV1(**mutation))
