from uuid import UUID

from data_platform.layer2_processing.contracts.v1.references import ImmutableArtifactReferenceV1
from data_platform.layer2_processing.m04_cleaning_normalization.public.v1 import (
    NormalizationBatchReferenceV1,
    NormalizationBatchResolveRequestV1,
)
from data_platform.layer2_processing.m05_entity_resolution.ports import (
    PolicyCatalog,
    UpstreamNormalizationPort,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v1 import EntityResolutionPolicyV1


class ResolveInput:
    def __init__(self, upstream: UpstreamNormalizationPort, policies: PolicyCatalog) -> None:
        self.upstream, self.policies = upstream, policies

    def __call__(
        self, organization_id: str, artifact_id: UUID, root: str, segment_id: str
    ) -> tuple[NormalizationBatchReferenceV1, EntityResolutionPolicyV1]:
        artifact = ImmutableArtifactReferenceV1(
            artifact_id=artifact_id,
            artifact_kind="NORMALIZATION_BATCH",
            artifact_version=1,
            checksum_sha256=root,
        )
        reference = self.upstream.resolve(
            NormalizationBatchResolveRequestV1(organization_id=organization_id, artifact=artifact)
        )
        policy = self.policies.resolve(organization_id, reference.root_checksum, segment_id)
        return reference, policy
