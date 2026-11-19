"""Capability-gated Layer 2 foundation composition with no business runtime wiring."""

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from data_platform.layer1.contracts.v2 import PublishedFileAssetReaderV2
from data_platform.layer2.cleaning_normalization.composition import (
    CleaningNormalizationComposition,
    CleaningNormalizationGate,
    build_cleaning_normalization_composition,
)
from data_platform.layer2.cleaning_normalization.ports import (
    NormalizationContentStore,
)
from data_platform.layer2.cleaning_normalization.ports import (
    UnitOfWorkFactory as NormalizationUnitOfWorkFactory,
)
from data_platform.layer2.database_api_mcp_ingestion.composition import (
    DatabaseApiMcpIngestionComposition,
    DatabaseApiMcpIngestionGate,
    build_database_api_mcp_ingestion_composition,
)
from data_platform.layer2.database_api_mcp_ingestion.ports import (
    PublishedStructuredAssetReader,
    RawContentStore,
)
from data_platform.layer2.database_api_mcp_ingestion.ports import (
    UnitOfWorkFactory as IngestionUnitOfWorkFactory,
)
from data_platform.layer2.document_extraction.composition import (
    DocumentExtractionComposition,
    DocumentExtractionGate,
    build_document_extraction_composition,
)
from data_platform.layer2.document_extraction.ports import (
    ExtractionContentStore,
    ParserRegistry,
    UnitOfWorkFactory,
)
from data_platform.layer2.entity_resolution.composition import (
    EntityResolutionRuntime,
    build_entity_resolution_runtime,
)
from data_platform.layer2.entity_resolution.ports import (
    BlockingIndex,
    ContentStore,
    PolicyCatalog,
)
from data_platform.layer2.entity_resolution.ports import (
    UnitOfWorkFactory as ResolutionUnitOfWorkFactory,
)
from data_platform.layer2.infrastructure import LocalArtifactSinkAdapter
from data_platform.layer2.ports import Layer3ArtifactPortV1
from data_platform.layer2.processing_workflow.composition import (
    ProcessingWorkflowComposition,
    ProcessingWorkflowGate,
    build_processing_workflow_composition,
)
from data_platform.layer2.processing_workflow.ports import (
    UnitOfWorkFactory as WorkflowUnitOfWorkFactory,
)
from data_platform.layer2.publication.composition import PublicationRuntime


@dataclass(frozen=True, slots=True)
class ModuleReadiness:
    state: Literal["NOT_CONFIGURED", "DEPENDENCY_UNAVAILABLE", "REGISTERED_NOT_READY", "READY"]
    reason: str
    action: str | None = None

    @property
    def ready(self) -> bool:
        return self.state == "READY"


@dataclass(frozen=True, slots=True)
class Layer2CapabilityGate:
    contract_bridge_passed: bool
    profile: Literal["development", "checkpoint", "production", "production_like"]
    enable_local_artifact_sink: bool = False
    enable_processing_workflow: bool = False
    processing_workflow_checkpoint_approved: bool = False
    enable_database_api_mcp_ingestion: bool = False
    database_api_mcp_ingestion_checkpoint_approved: bool = False
    enable_document_extraction: bool = False
    document_extraction_checkpoint_approved: bool = False
    file_reader_v2_enabled: bool = False
    enable_cleaning_normalization: bool = False
    cleaning_normalization_checkpoint_approved: bool = False
    enable_entity_resolution: bool = False
    entity_resolution_checkpoint_approved: bool = False
    enable_durable_publication: bool = False
    enable_semantic_enrichment: bool = False
    enable_chunking_embedding: bool = False
    enable_quality_review: bool = False


@dataclass(frozen=True, slots=True)
class Layer2FoundationComposition:
    artifact_port: Layer3ArtifactPortV1 | None
    processing_workflow: ProcessingWorkflowComposition | None = None
    database_api_mcp_ingestion: DatabaseApiMcpIngestionComposition | None = None
    document_extraction: DocumentExtractionComposition | None = None
    cleaning_normalization: CleaningNormalizationComposition | None = None
    entity_resolution: EntityResolutionRuntime | None = None
    publication: PublicationRuntime | None = None
    semantic_enrichment: object | None = None
    chunking_embedding: object | None = None
    quality_review: object | None = None
    module_readiness: dict[str, ModuleReadiness] | None = None
    business_runtime_mounted: bool = False


def build_layer2_foundation_composition(
    gate: Layer2CapabilityGate,
    *,
    local_artifact_root: Path | None = None,
    workflow_uow: WorkflowUnitOfWorkFactory | None = None,
    nosql_reader: PublishedStructuredAssetReader | None = None,
    nosql_content_root: Path | None = None,
    ingestion_uow: IngestionUnitOfWorkFactory | None = None,
    ingestion_content: RawContentStore | None = None,
    document_reader: PublishedFileAssetReaderV2 | None = None,
    document_parsers: ParserRegistry | None = None,
    document_uow: UnitOfWorkFactory | None = None,
    document_content: ExtractionContentStore | None = None,
    document_content_root: Path | None = None,
    normalization_content_root: Path | None = None,
    normalization_uow: NormalizationUnitOfWorkFactory | None = None,
    normalization_content: NormalizationContentStore | None = None,
    resolution_uow: ResolutionUnitOfWorkFactory | None = None,
    resolution_content_root: Path | None = None,
    resolution_policy_catalog: PolicyCatalog | None = None,
    resolution_block_index: BlockingIndex | None = None,
    resolution_content_store: ContentStore | None = None,
    resolution_organization_id: str | None = None,
    resolution_block_key_provider: Callable[[str], bytes] | None = None,
    publication_runtime: PublicationRuntime | None = None,
    semantic_enrichment_runtime: object | None = None,
    chunking_embedding_runtime: object | None = None,
    quality_review_runtime: object | None = None,
    extended_readiness: dict[str, ModuleReadiness] | None = None,
    workflow_policy: object | None = None,
) -> Layer2FoundationComposition:
    if not gate.contract_bridge_passed:
        raise ValueError("CP-L2-00 contract bridge capability is required")
    if gate.enable_local_artifact_sink and gate.profile in {"production", "production_like"}:
        raise ValueError("local artifact sink is forbidden in the production profile")
    if gate.profile in {"production", "production_like"}:
        if not gate.enable_durable_publication or publication_runtime is None:
            raise ValueError("production-like Layer 2 requires durable publication")
        if any(
            value is not None
            for value in (
                local_artifact_root,
                nosql_content_root,
                document_content_root,
                normalization_content_root,
                resolution_content_root,
            )
        ):
            raise ValueError("local content roots are forbidden in production-like Layer 2")
    if gate.enable_local_artifact_sink and local_artifact_root is None:
        raise ValueError("local_artifact_root is required when the local sink is enabled")
    artifact_port: Layer3ArtifactPortV1 | None = None
    if gate.enable_local_artifact_sink:
        artifact_port = LocalArtifactSinkAdapter(cast(Path, local_artifact_root))
    processing_workflow = None
    if gate.enable_processing_workflow:
        processing_workflow = build_processing_workflow_composition(
            ProcessingWorkflowGate(
                contract_bridge_passed=gate.contract_bridge_passed,
                runtime_enabled=True,
                checkpoint_approved=gate.processing_workflow_checkpoint_approved,
            ),
            uow_factory=workflow_uow,
            policy=cast(Any, workflow_policy),
            semantic_policy=(
                cast(Any, workflow_policy)
                if getattr(workflow_policy, "enable_m06", False)
                and getattr(workflow_policy, "m06_activation", None) == "MANUAL"
                else None
            ),
            embedding_policy=(
                cast(Any, workflow_policy)
                if getattr(workflow_policy, "enable_m07", False)
                and getattr(workflow_policy, "m07_activation", None) == "MANUAL"
                else None
            ),
            quality_policy=(
                cast(Any, workflow_policy)
                if getattr(workflow_policy, "enable_m08", False)
                and getattr(workflow_policy, "m08_activation", None) == "MANUAL"
                else None
            ),
        )
    database_api_mcp_ingestion = None
    if gate.enable_database_api_mcp_ingestion:
        if nosql_reader is None:
            raise ValueError("nosql_reader is required when M02 is enabled")
        database_api_mcp_ingestion = build_database_api_mcp_ingestion_composition(
            DatabaseApiMcpIngestionGate(
                contract_bridge_passed=gate.contract_bridge_passed,
                runtime_enabled=True,
                checkpoint_approved=gate.database_api_mcp_ingestion_checkpoint_approved,
                profile=gate.profile,
            ),
            reader=nosql_reader,
            content=ingestion_content,
            local_content_root=nosql_content_root,
            uow_factory=ingestion_uow,
        )
    document_extraction = None
    if gate.enable_document_extraction:
        if document_reader is None or document_parsers is None or document_uow is None:
            raise ValueError("M03 reader, parsers and unit of work are required when enabled")
        document_extraction = build_document_extraction_composition(
            DocumentExtractionGate(
                contract_bridge_passed=gate.contract_bridge_passed,
                file_reader_v2_enabled=gate.file_reader_v2_enabled,
                runtime_enabled=True,
                checkpoint_approved=gate.document_extraction_checkpoint_approved,
                profile=gate.profile,
            ),
            reader=document_reader,
            parsers=document_parsers,
            uow=document_uow,
            content=document_content,
            local_content_root=document_content_root,
        )
    cleaning_normalization = None
    if gate.enable_cleaning_normalization:
        if not gate.cleaning_normalization_checkpoint_approved:
            raise ValueError("M04 runtime requires explicit CP-L2-02 approval")
        if normalization_content_root is None and normalization_content is None:
            raise ValueError("a normalization content adapter is required when M04 is enabled")
        cleaning_normalization = build_cleaning_normalization_composition(
            CleaningNormalizationGate(
                contract_checkpoint_passed=True,
                runtime_enabled=True,
                checkpoint_approved=True,
                profile=gate.profile,
            ),
            local_content_root=normalization_content_root,
            content=normalization_content,
            uow_factory=normalization_uow,
        )
    entity_resolution = None
    if gate.enable_entity_resolution:
        if not gate.entity_resolution_checkpoint_approved:
            raise ValueError("M05 runtime requires explicit CP-L2-03 approval")
        entity_resolution = build_entity_resolution_runtime(
            environment=gate.profile,
            auto_link_enabled=False,
            uow_factory=resolution_uow,
            policy_catalog=resolution_policy_catalog,
            block_index=resolution_block_index,
            content_store=resolution_content_store,
            local_content_root=resolution_content_root,
            organization_id=resolution_organization_id,
            block_key_provider=resolution_block_key_provider,
        )
    base_requested = (
        gate.enable_processing_workflow,
        gate.enable_database_api_mcp_ingestion,
        gate.enable_document_extraction,
        gate.enable_cleaning_normalization,
        gate.enable_entity_resolution,
    )
    base_mounted = all(base_requested) and all(
        component is not None
        for component in (
            processing_workflow,
            database_api_mcp_ingestion,
            document_extraction,
            cleaning_normalization,
            entity_resolution,
        )
    )
    extended_components = (
        semantic_enrichment_runtime,
        chunking_embedding_runtime,
        quality_review_runtime,
    )
    extended_supplied = any(component is not None for component in extended_components)
    # Each supplied extended module must be enabled; M06 may run alone (the
    # M01-M06 policy) while M07/M08 are still being configured.
    extended_mounted = not extended_supplied or all(
        enabled == (component is not None)
        for enabled, component in (
            (gate.enable_semantic_enrichment, semantic_enrichment_runtime),
            (gate.enable_chunking_embedding, chunking_embedding_runtime),
            (gate.enable_quality_review, quality_review_runtime),
        )
    )
    mounted = base_mounted and extended_mounted
    return Layer2FoundationComposition(
        artifact_port=artifact_port,
        processing_workflow=processing_workflow,
        database_api_mcp_ingestion=database_api_mcp_ingestion,
        document_extraction=document_extraction,
        cleaning_normalization=cleaning_normalization,
        entity_resolution=entity_resolution,
        publication=publication_runtime,
        semantic_enrichment=semantic_enrichment_runtime,
        chunking_embedding=chunking_embedding_runtime,
        quality_review=quality_review_runtime,
        module_readiness=extended_readiness or {},
        business_runtime_mounted=mounted,
    )


__all__ = [
    "Layer2CapabilityGate",
    "Layer2FoundationComposition",
    "ModuleReadiness",
    "build_layer2_foundation_composition",
]
