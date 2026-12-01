"""Resolve exact role-bound inputs and fail-closed configuration."""

from uuid import UUID

from data_platform.layer2_processing.m01_processing_workflow.public.v2 import (
    InputRole,
    ModuleInputBundleV1,
)
from data_platform.layer2_processing.m04_cleaning_normalization.public.v2 import (
    NormalizationBatchResolveRequestV2,
)
from data_platform.layer2_processing.m05_entity_resolution.public.v2 import (
    EntityResolutionBatchReadRequestV2,
)
from data_platform.layer2_processing.m06_semantic_enrichment.domain.errors import (
    SemanticDomainError,
    SemanticErrorCode,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.policies import (
    PolicyRegistryPort,
)
from data_platform.layer2_processing.m06_semantic_enrichment.ports.upstream import (
    EntityReaderPort,
    NormalizationReaderPort,
)
from data_platform.layer2_processing.m06_semantic_enrichment.public.v1 import SemanticExecutionMode

from ..models import ResolvedSemanticInput


class ResolveInput:
    def __init__(
        self,
        normalization: NormalizationReaderPort,
        entities: EntityReaderPort,
        registries: PolicyRegistryPort,
    ) -> None:
        self._normalization = normalization
        self._entities = entities
        self._registries = registries

    def __call__(
        self, bundle: ModuleInputBundleV1, mode: SemanticExecutionMode
    ) -> ResolvedSemanticInput:
        normalized_ref = bundle.require(InputRole.NORMALIZATION_BATCH)
        normalization = self._normalization.resolve(
            NormalizationBatchResolveRequestV2(
                organization_id=bundle.organization_id,
                consumer_module="L2-M06",
                batch_id=UUID(normalized_ref.object_id),
                batch_version=normalized_ref.version,
                root_checksum=normalized_ref.checksum,
            )
        )
        entity_resolution = None
        entity_roles = [
            item.reference
            for item in bundle.inputs
            if item.role == InputRole.ENTITY_RESOLUTION_BATCH
        ]
        if entity_roles:
            entity_ref = entity_roles[0]
            entity_resolution = self._entities.resolve(
                EntityResolutionBatchReadRequestV2(
                    organization_id=bundle.organization_id,
                    consumer_module="L2-M06",
                    batch_id=UUID(entity_ref.object_id),
                    batch_version=entity_ref.version,
                    root_checksum=entity_ref.checksum,
                )
            )
        context_checksum = bundle.require(InputRole.CONTEXT_SET).checksum
        policy_checksum = bundle.require(InputRole.POLICY_BUNDLE).checksum
        schema_checksum = bundle.require(InputRole.SCHEMA_ASSIGNMENT).checksum
        context = self._registries.resolve_context(bundle.organization_id, context_checksum)
        policy = self._registries.resolve_policy(bundle.organization_id, policy_checksum)
        schema = self._registries.resolve_schema(bundle.organization_id, schema_checksum)
        profile = None
        if mode != SemanticExecutionMode.RULE_ONLY:
            profile_roles = [
                item.reference for item in bundle.inputs if item.role == InputRole.MODEL_PROFILE
            ]
            if not profile_roles:
                raise SemanticDomainError(SemanticErrorCode.BLOCKED_CONFIGURATION)
            profile = self._registries.resolve_profile(
                bundle.organization_id, profile_roles[0].checksum
            )
        if any(item.state != "APPROVED" for item in (context, policy, schema)):
            raise SemanticDomainError(SemanticErrorCode.BLOCKED_CONFIGURATION)
        return ResolvedSemanticInput(
            organization_id=bundle.organization_id,
            run_id=str(bundle.run_id),
            step_id=str(bundle.step_id),
            generation=bundle.generation,
            input_root=bundle.input_root,
            normalization=normalization,
            entity_resolution=entity_resolution,
            context=context,
            policy=policy,
            schema=schema,
            mode=mode,
            model_profile=profile,
        )


__all__ = ["ResolveInput"]
