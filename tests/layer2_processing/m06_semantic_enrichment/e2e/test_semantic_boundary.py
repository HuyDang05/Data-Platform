from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    NormalizationBatchPageV2,
    NormalizationBatchReadRequestV2,
    NormalizationBatchReferenceV2,
    NormalizationBatchResolveRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.composition import (
    build_semantic_enrichment_runtime,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.repositories import (
    InMemorySemanticStore,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.db.unit_of_work import (
    InMemorySemanticUnitOfWorkFactory,
)
from data_platform.layer2_processing.m06_semantic_enrichment.infrastructure.policy_registry import (
    InMemoryPolicyRegistry,
)


class NormalizationReader:
    def resolve(self, request: NormalizationBatchResolveRequestV2) -> NormalizationBatchReferenceV2:
        raise NotImplementedError

    def read_page(self, request: NormalizationBatchReadRequestV2) -> NormalizationBatchPageV2:
        raise NotImplementedError


def test_rule_only_runtime_is_explicit_and_independently_composable() -> None:
    runtime = build_semantic_enrichment_runtime(
        uow_factory=InMemorySemanticUnitOfWorkFactory(InMemorySemanticStore()),
        normalization=NormalizationReader(),
        registry=InMemoryPolicyRegistry(),
    )
    assert not runtime.model_enabled
    assert runtime.entities is None
