"""Closed deterministic routing rules; no executable expressions or store reads."""

from dataclasses import dataclass

from .capabilities import Capability, CapabilityModality, capability_for
from .errors import PlannerError, ReasonCode
from .filters import FilterSet
from .steps import Necessity, OutputKind, ProfileBinding, StepDraft, StepLimits, StepModality
from .values import (
    EntityKind,
    EvidenceRequirement,
    QueryKind,
    QueryMode,
    QuerySemantics,
    SnapshotBinding,
)


@dataclass(frozen=True, slots=True)
class RuleSelection:
    drafts: tuple[StepDraft, ...]
    warnings: tuple[str, ...] = ()


def _ready(
    capabilities: tuple[Capability, ...],
    binding: SnapshotBinding,
    modality: CapabilityModality,
    filters: FilterSet,
) -> Capability:
    capability = capability_for(capabilities, binding.scope_key, modality)
    capability.require_ready()
    capability.require_filters(filters)
    capability.require_selector(binding.selector_mode)
    return capability


def _structured(binding: SnapshotBinding, query: QuerySemantics, filters: FilterSet) -> StepDraft:
    if query.anchor is None:
        anchor_kind, anchor_id = "STEP_OUTPUT", "structured-filter"
    else:
        anchor_kind, anchor_id = query.anchor.kind.value, query.anchor.stable_id
    return StepDraft(
        modality=StepModality.STRUCTURED,
        necessity=Necessity.REQUIRED,
        reason_code="EXACT-ID-LOOKUP" if query.anchor else "ALLOWLISTED-STRUCTURED-FILTER",
        binding_ref=binding.binding_ref,
        input_anchor_kind=anchor_kind,
        input_anchor_id=anchor_id,
        filters=filters,
        output_kind=OutputKind.ENTITY_REF if query.anchor else OutputKind.FACT_REF,
        limits=StepLimits(page_size=1 if query.anchor else None),
    )


def _lineage(
    binding: SnapshotBinding,
    query: QuerySemantics,
    filters: FilterSet,
    dependency: int | None = None,
) -> StepDraft:
    anchor = query.anchor
    return StepDraft(
        modality=StepModality.LINEAGE,
        necessity=Necessity.REQUIRED,
        reason_code="SOURCE-EVIDENCE-REQUIRED",
        binding_ref=binding.binding_ref,
        input_anchor_kind=anchor.kind.value if anchor and dependency is None else "STEP_OUTPUT",
        input_anchor_id=anchor.stable_id if anchor and dependency is None else "evidence-reference",
        filters=filters,
        output_kind=OutputKind.SOURCE_REF,
        limits=StepLimits(lineage_limit=100, lineage_max_edges=12, fan_out=20),
        depends_on_ordinals=() if dependency is None else (dependency,),
    )


def _profile(capability: Capability) -> ProfileBinding:
    capability.require_text_profile()
    if capability.profile_root is None:  # defensive guard after the typed profile check
        raise PlannerError(ReasonCode.PROFILE_MISMATCH, "profile root is unavailable", "L3_M02")
    return ProfileBinding(
        profile_root=capability.profile_root,
        model_id=capability.model_id,
        model_revision=capability.model_revision,
        vocabulary_root=capability.vocabulary_root,
    )


def _text_draft(
    binding: SnapshotBinding,
    query: QuerySemantics,
    filters: FilterSet,
    capability: Capability,
) -> StepDraft:
    modality = StepModality(capability.modality.value)
    return StepDraft(
        modality=modality,
        necessity=Necessity.REQUIRED,
        reason_code="GENERAL-TEXT-RETRIEVAL",
        binding_ref=binding.binding_ref,
        input_anchor_kind="STEP_OUTPUT",
        input_anchor_id=f"query-preparation:{modality.value.lower()}",
        filters=filters,
        output_kind=OutputKind.CHUNK_REF,
        limits=StepLimits(top_k=20),
        profile=_profile(capability),
    )


def select_rules(
    query: QuerySemantics,
    bindings: tuple[SnapshotBinding, ...],
    capabilities: tuple[Capability, ...],
    filters: FilterSet,
) -> RuleSelection:
    if query.kind == QueryKind.AMBIGUOUS_IDENTITY:
        raise PlannerError(ReasonCode.QUERY_AMBIGUOUS, "stable identity is required")
    drafts: list[StepDraft] = []
    warnings: list[str] = []
    for binding in sorted(bindings, key=lambda item: item.scope_key):
        if query.kind in {QueryKind.EXACT_ENTITY, QueryKind.STRUCTURED_FILTER}:
            _ready(capabilities, binding, CapabilityModality.CURATED, filters)
            drafts.append(_structured(binding, query, filters))
            if query.evidence == EvidenceRequirement.SOURCE_REQUIRED:
                _ready(capabilities, binding, CapabilityModality.LINEAGE, filters)
                drafts.append(_lineage(binding, query, filters, len(drafts)))
            continue
        if query.kind == QueryKind.PROVENANCE:
            _ready(capabilities, binding, CapabilityModality.LINEAGE, filters)
            drafts.append(_lineage(binding, query, filters))
            continue
        if query.kind == QueryKind.TYPED_RELATIONSHIP:
            if (
                query.anchor
                and query.anchor.kind == EntityKind.ORDER
                and "DOCUMENT_MENTION" in query.entity_types
            ):
                raise PlannerError(
                    ReasonCode.UNSUPPORTED_RELATION_PATH,
                    "required typed relation path is not published",
                    "L3_M03",
                    "RETRY_AFTER_DEPENDENCY_READY",
                )
            _ready(capabilities, binding, CapabilityModality.CURATED, filters)
            graph = _ready(capabilities, binding, CapabilityModality.GRAPH, filters)
            drafts.append(_structured(binding, query, filters))
            graph.require_selector(binding.selector_mode)
            drafts.append(
                StepDraft(
                    modality=StepModality.GRAPH,
                    necessity=Necessity.REQUIRED,
                    reason_code="TYPED-RELATIONSHIP-PATH",
                    binding_ref=binding.binding_ref,
                    input_anchor_kind="STEP_OUTPUT",
                    input_anchor_id="structured-anchor",
                    filters=filters,
                    output_kind=OutputKind.GRAPH_PATH_REF,
                    limits=StepLimits(max_hops=3, max_nodes=100),
                    depends_on_ordinals=(len(drafts),),
                )
            )
            continue
        if query.kind == QueryKind.RELEVANT_TEXT:
            if query.mode == QueryMode.LEXICAL:
                drafts.append(
                    _text_draft(
                        binding,
                        query,
                        filters,
                        _ready(capabilities, binding, CapabilityModality.LEXICAL, filters),
                    )
                )
            elif query.mode == QueryMode.DENSE:
                drafts.append(
                    _text_draft(
                        binding,
                        query,
                        filters,
                        _ready(capabilities, binding, CapabilityModality.DENSE, filters),
                    )
                )
            elif query.mode == QueryMode.HYBRID:
                drafts.append(
                    _text_draft(
                        binding,
                        query,
                        filters,
                        _ready(capabilities, binding, CapabilityModality.LEXICAL, filters),
                    )
                )
                drafts.append(
                    _text_draft(
                        binding,
                        query,
                        filters,
                        _ready(capabilities, binding, CapabilityModality.DENSE, filters),
                    )
                )
            elif query.mode == QueryMode.AUTO:
                lexical = _ready(capabilities, binding, CapabilityModality.LEXICAL, filters)
                drafts.append(_text_draft(binding, query, filters, lexical))
                try:
                    dense = _ready(capabilities, binding, CapabilityModality.DENSE, filters)
                    drafts.append(_text_draft(binding, query, filters, dense))
                except PlannerError:
                    if query.evidence != EvidenceRequirement.DISCOVERY_ONLY:
                        raise
                    warnings.append(ReasonCode.AUTO_DENSE_OMITTED.value)
            else:
                raise PlannerError(ReasonCode.UNSUPPORTED_CAPABILITY, "text mode is unsupported")
            continue
        raise PlannerError(ReasonCode.CONTRACT_UNSUPPORTED, "query kind is unsupported")
    return RuleSelection(tuple(drafts), tuple(sorted(set(warnings))))


__all__ = ["RuleSelection", "select_rules"]
