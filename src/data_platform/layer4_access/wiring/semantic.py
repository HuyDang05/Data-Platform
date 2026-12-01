"""Text questions: L3-M02 serving profiles, L2-M07 query preparation and the real L4-M04 branch.

Serving profiles
    Before planning, each bound scope is asked (L3-M02 ``VectorProfileCatalogPortV1``, same
    authorization and CURRENT tuple as search) which lexical/dense profiles serve its manifest.
    A scope without a vector projection has no text capability. The dense capability is offered
    only when the L2-M07 encoder composed in this process has exactly the served fingerprint.
Query preparation
    L2-M07 (owner of analyzer, vocabulary and encoder) prepares the query in the served space;
    Layer 3 never tokenizes and Layer 4 never imports M07 internals.
Branch
    M02 plans one step per modality. M04 owns RRF, so the first text step of a binding runs one
    M04 request with every planned modality (LEXICAL, DENSE or HYBRID) and the sibling step reuses
    that result. A question with no indexed term is an honest ``NO_MATCH`` (no store call); in a
    hybrid plan it narrows to dense with a warning. M04 hydrates its final candidates through
    the L3-M02 content port (masked source spans of the exact citation map); a candidate it
    cannot hydrate stays pointer-only relevance context.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from dataclasses import dataclass, field
from typing import Any, cast

from data_platform.layer2_processing.m07_chunking_embedding.public.v2.query_preparation import (
    PreparedQueryV2,
    QueryPreparationError,
    QueryPreparationPortV2,
    QueryPreparationRequestV2,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.content import ChunkContentPortV1
from data_platform.layer3_storage.m02_vector_index.public.v1.profiles import (
    ServingProfilesRequestV1,
    ServingProfilesResultV1,
    ServingProfileV1,
)
from data_platform.layer3_storage.m02_vector_index.public.v1.search import VectorSearchPortV1
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DeadlineExceeded,
    DependencyUnavailable,
    SnapshotUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.outcomes import BranchState
from data_platform.layer4_access.m01_unified_access.domain.snapshots import SnapshotSet
from data_platform.layer4_access.m01_unified_access.ports.planner import PlanBranch
from data_platform.layer4_access.m01_unified_access.ports.policy import AuthorizedContext
from data_platform.layer4_access.m01_unified_access.ports.retrievers import RetrievalOutcome
from data_platform.layer4_access.m04_semantic_retriever.application.ports import (
    PreparationCapability,
    PreparedDenseQuery,
    PreparedLexicalQuery,
    PreparedQuery,
)
from data_platform.layer4_access.m04_semantic_retriever.composition import build_semantic_retriever
from data_platform.layer4_access.m04_semantic_retriever.domain.errors import (
    DependencyError,
    ReasonCode,
)
from data_platform.layer4_access.m04_semantic_retriever.domain.values import (
    Modality,
    QueryData,
    TermWeight,
    VersionRef,
)
from data_platform.layer4_access.m04_semantic_retriever.infrastructure.l3_vector import (
    L3ChunkContentAdapter,
    L3VectorSearchAdapter,
)
from data_platform.layer4_access.m04_semantic_retriever.public.v1.retrieval import (
    SemanticExecutionRequestV1,
    SemanticRetrievalResultV1,
)

from .grant import PlannedStep, RequestGrant


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


SEMANTIC_CONTRACT = "data-platform.l4.m04.semantic-result.v1"
TEXT_MODALITIES = ("LEXICAL", "DENSE")
PREPARATION_PRODUCER = "data-platform.l2.m07.query-preparation.v2"
SEARCH_PRODUCER = "data-platform.l3.m02.vector-search.v1"
LEXICAL_NO_TERMS_WARNING = "L4_M04_LEXICAL_NO_INDEXED_TERMS"
NO_TEXT_INDEX_WARNING = "L4_TEXT_INDEX_UNAVAILABLE_FOR_SCOPE"
_FILTER_DIMENSIONS = ("ASSET", "DOCUMENT", "DOCUMENT_TYPE", "CLASSIFICATION")
_PREPARATION_ERRORS = {
    "L2-M07-QUERY-PROFILE-MISMATCH": ReasonCode.PROFILE_MISMATCH,
    "L2-M07-QUERY-ANALYZER-MISMATCH": ReasonCode.PROFILE_MISMATCH,
    "L2-M07-QUERY-INVALID": ReasonCode.QUERY_INVALID,
    "L2-M07-QUERY-TENANT-MISMATCH": ReasonCode.TENANT_MISMATCH,
}
_FAILURES: dict[str, type[Exception]] = {
    "DENIED": AccessDenied,
    "TENANT_MISMATCH": AccessDenied,
    "VISIBILITY_MISMATCH": SnapshotUnavailable,
    "DEADLINE_EXCEEDED": DeadlineExceeded,
}


def query_checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dense_model_revision(profile: ServingProfileV1) -> str:
    """The served profile root pins the model when L3 recorded no separate revision."""
    return profile.model_revision or f"profile-{profile.profile_root[:32]}"


@dataclass(slots=True)
class TextState:
    """Request-scoped text-question state carried on ``RequestGrant.text``."""

    text: str
    #: The caller's ``top_k`` (M02 plans text steps with the maximum depth).
    top_k: int = 10
    #: scope_key -> modality -> served profile (only modalities this process can prepare).
    profiles: dict[str, dict[str, ServingProfileV1]] = field(default_factory=dict)
    #: binding_ref -> step id that holds the executed M04 result.
    executed: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


class ServingProfileReader:
    """Discover, per bound scope, the profiles this process can serve text questions over."""

    def __init__(self, catalog: Any, preparation: QueryPreparationPortV2) -> None:
        self._catalog = catalog
        self._preparation = preparation

    async def discover(self, grant: RequestGrant, text: str, top_k: int = 10) -> TextState:
        if not grant.store_roles.vector:
            raise AccessDenied("principal has no reviewed vector store role")
        state = TextState(text, top_k)
        dense_root = self._preparation.dense_profile_root()
        for scope, binding in sorted(grant.bindings.items()):
            projection = binding.store_projection_versions.get("L3-M02")
            if projection is None:
                state.warnings.append(NO_TEXT_INDEX_WARNING)
                continue
            request = ServingProfilesRequestV1.model_validate(
                {
                    "organization_id": binding.organization_id,
                    "correlation_id": grant.correlation_id,
                    "authorization": _store_authorization(grant, scope),
                    "visibility": {
                        "mode": "CURRENT",
                        "scope_key": scope,
                        "manifest_id": binding.manifest_id,
                        "manifest_version": binding.manifest_version,
                        "manifest_checksum": binding.manifest_checksum,
                        "receipt_id": binding.receipt_id,
                        "receipt_checksum": binding.receipt_checksum,
                        "projection_version": projection,
                    },
                }
            )
            result: ServingProfilesResultV1 = await asyncio.to_thread(
                self._catalog.describe, request
            )
            if result.status == "DENIED":
                code = result.error.code if result.error else ""
                if code == "L3-M02-VISIBILITY-MISMATCH":
                    raise SnapshotUnavailable("vector projection differs from the bound head")
                raise AccessDenied("vector store denied the profile catalog")
            if result.status != "OK":
                raise DependencyUnavailable("vector profile catalog is unavailable")
            served: dict[str, ServingProfileV1] = {}
            for profile in result.profiles:
                if profile.kind in served:
                    continue  # one profile per modality and manifest; the first by root wins
                if profile.kind == "DENSE" and profile.profile_root != dense_root:
                    continue  # the encoder composed here cannot prepare this space
                served[profile.kind] = profile
            if served:
                state.profiles[scope] = served
            else:
                state.warnings.append(NO_TEXT_INDEX_WARNING)
        if not state.profiles:
            raise DependencyUnavailable("no text index serves the requested scopes")
        state.warnings = sorted(set(state.warnings))
        return state


def _store_authorization(grant: RequestGrant, scope: str) -> dict[str, Any]:
    scopes = [scope, "pii"] if grant.store_roles.pii else [scope]
    return {
        "principal_id": grant.context.principal_id,
        "roles": list(grant.store_roles.vector),
        "data_scopes": scopes,
        "purpose_code": grant.store_purpose,
        "policy_version": str(grant.context.policy_revision),
    }


def planner_capability(scope: str, profile: ServingProfileV1) -> dict[str, Any]:
    """M02 capability profile of one served text modality."""
    capability: dict[str, Any] = {
        "scope_key": scope,
        "modality": profile.kind,
        "state": "AVAILABLE",
        "producer": {"id": SEARCH_PRODUCER, "version": 1, "checksum": _sha(SEARCH_PRODUCER)},
        "supported_filter_dimensions": ["SCOPE", *_FILTER_DIMENSIONS],
        "selector_modes": ["CURRENT"],
        "profile_root": profile.profile_root,
    }
    if profile.kind == "LEXICAL":
        capability["vocabulary_root"] = profile.vocabulary_root
    else:
        capability["model_id"] = profile.model_id
        capability["model_revision"] = dense_model_revision(profile)
    return capability


class _RequestPreparation:
    """Request-scoped M04 ``QueryPreparationPort`` over the L2-M07 public port."""

    def __init__(
        self,
        port: QueryPreparationPortV2,
        organization_id: str,
        correlation_id: str,
        prepared: dict[Modality, PreparedQueryV2],
    ) -> None:
        self._port = port
        self._organization_id = organization_id
        self._correlation_id = correlation_id
        self._prepared = prepared

    def prepare(self, query: QueryData, capability: PreparationCapability) -> PreparedQuery:
        result = self._prepared.get(capability.modality)
        if result is None:
            result = prepare_with(
                self._port, self._organization_id, self._correlation_id, query.text, capability
            )
        if result.profile_root != capability.profile_root:
            raise DependencyError(ReasonCode.PROFILE_MISMATCH, "prepared profile differs")
        if capability.modality is Modality.LEXICAL:
            if result.status != "PREPARED":
                raise DependencyError(ReasonCode.QUERY_INVALID, "query has no indexed terms")
            return PreparedLexicalQuery(
                producer=capability.producer,
                analyzer_root=str(result.analyzer_root),
                vocabulary_root=str(result.vocabulary_root),
                profile_root=result.profile_root,
                query_checksum=query.checksum,
                weights=tuple(TermWeight(item.term_id, item.weight) for item in result.weights),
            )
        if result.model_id != capability.model_id:
            raise DependencyError(ReasonCode.PROFILE_MISMATCH, "dense model differs")
        return PreparedDenseQuery(
            producer=capability.producer,
            model_id=str(capability.model_id),
            model_revision=str(capability.model_revision),
            preprocessing_fingerprint=str(capability.preprocessing_fingerprint),
            profile_root=result.profile_root,
            query_checksum=query.checksum,
            values=result.values,
        )


def prepare_with(
    port: QueryPreparationPortV2,
    organization_id: str,
    correlation_id: str,
    text: str,
    capability: PreparationCapability,
) -> PreparedQueryV2:
    lexical = capability.modality is Modality.LEXICAL
    try:
        return port.prepare(
            QueryPreparationRequestV2(
                organization_id=organization_id,
                correlation_id=correlation_id,
                modality=capability.modality.value,
                text=text,
                expected_profile_root=capability.profile_root,
                expected_analyzer_root=capability.analyzer_root if lexical else None,
                expected_vocabulary_root=capability.vocabulary_root if lexical else None,
            )
        )
    except QueryPreparationError as error:
        reason = _PREPARATION_ERRORS.get(error.code, ReasonCode.PREPARATION_NOT_READY)
        raise DependencyError(reason, "query preparation was refused") from error


def _capability(profile: ServingProfileV1) -> PreparationCapability:
    lexical = profile.kind == "LEXICAL"
    return PreparationCapability(
        modality=Modality(profile.kind),
        state="AVAILABLE",
        producer=_producer(),
        profile_root=profile.profile_root,
        analyzer_root=profile.analyzer_root if lexical else None,
        vocabulary_root=profile.vocabulary_root if lexical else None,
        model_id=None if lexical else profile.model_id,
        model_revision=None if lexical else dense_model_revision(profile),
        preprocessing_fingerprint=None
        if lexical
        else (profile.preprocessing_root or profile.profile_root),
        dimension=None if lexical else profile.dimension,
    )


def _producer() -> VersionRef:
    return VersionRef(PREPARATION_PRODUCER, "2", _sha(PREPARATION_PRODUCER))


def _public_capability(capability: PreparationCapability) -> dict[str, Any]:
    return {
        "modality": capability.modality.value,
        "state": capability.state,
        "producer": {
            "id": capability.producer.id,
            "version": capability.producer.version,
            "checksum": capability.producer.checksum,
        },
        "profile_root": capability.profile_root,
        "analyzer_root": capability.analyzer_root,
        "vocabulary_root": capability.vocabulary_root,
        "model_id": capability.model_id,
        "model_revision": capability.model_revision,
        "preprocessing_fingerprint": capability.preprocessing_fingerprint,
        "dimension": capability.dimension,
    }


class SemanticBranch:
    def __init__(self, search: VectorSearchPortV1, preparation: QueryPreparationPortV2) -> None:
        self._search = L3VectorSearchAdapter(search)
        # L3-M02 owns masked chunk text; M04 hydrates its final candidates through it.
        content = getattr(search, "read_content", None)
        self._content = (
            None if content is None else L3ChunkContentAdapter(cast(ChunkContentPortV1, search))
        )
        self._preparation = preparation

    async def execute(
        self,
        branch: PlanBranch,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
        deadline_monotonic: float,
    ) -> RetrievalOutcome:
        del snapshots
        grant = context.opaque
        planned = branch.opaque
        if not isinstance(grant, RequestGrant) or not isinstance(planned, PlannedStep):
            raise AccessDenied("branch was not authorized and planned by this wiring")
        text = grant.text
        if not isinstance(text, TextState):
            raise DependencyUnavailable("text branch without a prepared text question")
        step = planned.step
        executed = text.executed.get(step.binding_ref)
        if executed is None:
            result = await self._run(grant, text, step, deadline_monotonic)
            text.executed[step.binding_ref] = step.step_id
            grant.results[step.step_id] = result
        else:
            result = grant.results[executed]
        return _outcome(branch, result)

    async def _run(
        self, grant: RequestGrant, text: TextState, step: Any, deadline_monotonic: float
    ) -> dict[str, Any]:
        binding = grant.binding_by_ref(step.binding_ref)
        profiles = text.profiles.get(binding.scope_key, {})
        steps = [
            item
            for item in grant.plan.plan.steps
            if item.binding_ref == step.binding_ref and item.modality in TEXT_MODALITIES
        ]
        capabilities = {
            Modality(item.modality): _capability(profiles[item.modality])
            for item in steps
            if item.modality in profiles
        }
        if len(capabilities) != len(steps):
            raise DependencyUnavailable("planned text modality has no served profile")
        checksum = query_checksum(text.text)
        prepared: dict[Modality, PreparedQueryV2] = {}
        warnings: list[str] = []
        if Modality.LEXICAL in capabilities:
            lexical = await asyncio.to_thread(
                prepare_with,
                self._preparation,
                grant.context.organization_id,
                grant.correlation_id,
                text.text,
                capabilities[Modality.LEXICAL],
            )
            if lexical.status == "NO_KNOWN_TERMS":
                # A wiring warning for the M01 response; M04/M07 warning namespaces stay owner-only.
                text.warnings = sorted({*text.warnings, LEXICAL_NO_TERMS_WARNING})
                if len(capabilities) == 1:
                    return _no_match(grant, step, capabilities[Modality.LEXICAL], warnings)
                del capabilities[Modality.LEXICAL]
                steps = [item for item in steps if item.modality != "LEXICAL"]
            else:
                prepared[Modality.LEXICAL] = lexical
        mode = "HYBRID" if len(capabilities) == 2 else next(iter(capabilities)).value
        request = SemanticExecutionRequestV1.model_validate(
            {
                "request_id": grant.context.request_id,
                "correlation_id": grant.correlation_id,
                "organization_id": grant.context.organization_id,
                "plan_id": grant.plan.plan.plan_id,
                "selected_mode": mode,
                "branches": [
                    {
                        "step_id": item.step_id,
                        "modality": item.modality,
                        "necessity": item.necessity,
                        "on_failure": item.on_failure,
                        "profile_root": capabilities[Modality(item.modality)].profile_root,
                    }
                    for item in steps
                ],
                "query": {"text": text.text, "query_checksum": checksum},
                "authorization": {
                    "principal_id": grant.context.principal_id,
                    "organization_id": grant.context.organization_id,
                    "roles": list(grant.store_roles.vector),
                    "purpose_code": grant.store_purpose,
                    "policy": {
                        "id": grant.context.policy_id,
                        "version": str(grant.context.policy_revision),
                        "checksum": grant.policy_checksum,
                    },
                    "permitted_scope_keys": _store_authorization(grant, binding.scope_key)[
                        "data_scopes"
                    ],
                },
                "binding": {
                    "mode": "CURRENT",
                    "binding_ref": binding.binding_ref,
                    "organization_id": binding.organization_id,
                    "scope_key": binding.scope_key,
                    "manifest_id": binding.manifest_id,
                    "manifest_version": binding.manifest_version,
                    "manifest_checksum": binding.manifest_checksum,
                    "receipt_id": binding.receipt_id,
                    "receipt_checksum": binding.receipt_checksum,
                    "projection_version": binding.store_projection_versions["L3-M02"],
                },
                "filter_proofs": [
                    {
                        "dimension": dimension,
                        "state": "SUPPORTED_PRE_RANK",
                        "producer_contract_checksum": _sha(SEARCH_PRODUCER),
                    }
                    for dimension in _FILTER_DIMENSIONS
                ],
                "preparation_capabilities": [
                    _public_capability(capabilities[Modality(item.modality)]) for item in steps
                ],
                "budget": {
                    "candidate_depth": 20,
                    "top_k": min(text.top_k, step.limits.top_k or 20),
                    # The request deadline bounds the step (see StructuredBranch).
                    "remaining_deadline_ms": max(
                        1, int((deadline_monotonic - time.monotonic()) * 1000)
                    ),
                    "max_transient_retries": 0,
                    "requested_path": "AUTO",
                },
                "planner_warning_codes": warnings,
            }
        )
        facade = build_semantic_retriever(
            {
                modality: _RequestPreparation(
                    self._preparation,
                    grant.context.organization_id,
                    grant.correlation_id,
                    prepared,
                )
                for modality in capabilities
            },
            self._search,
            m02_contract_accepted=True,
            m08_contract_accepted=True,
            lexical_preparation_accepted=True,
            dense_preparation_accepted=True,
            l3_m02_contract_accepted=True,
            l3_m04_binding_accepted=True,
            content_port=self._content,
        )
        result: SemanticRetrievalResultV1 = await asyncio.to_thread(facade.retrieve, request)
        return result.model_dump(mode="json")


def _no_match(
    grant: RequestGrant, step: Any, capability: PreparationCapability, warnings: list[str]
) -> dict[str, Any]:
    binding = grant.binding_by_ref(step.binding_ref)
    return SemanticRetrievalResultV1.model_validate(
        {
            "request_id": grant.context.request_id,
            "correlation_id": grant.correlation_id,
            "organization_id": grant.context.organization_id,
            "plan_id": grant.plan.plan.plan_id,
            "status": "NO_MATCH",
            "requested_mode": "LEXICAL",
            "executed_mode": "LEXICAL",
            "policy_checksum": grant.policy_checksum,
            "binding_ref": binding.binding_ref,
            "profile_roots": [capability.profile_root],
            "branch_outcomes": [
                {"modality": "LEXICAL", "status": "OK", "attempt_count": 1, "search_call_count": 0}
            ],
            "search_call_count": 0,
            "warning_codes": warnings,
        }
    ).model_dump(mode="json")


def _outcome(branch: PlanBranch, result: dict[str, Any]) -> RetrievalOutcome:
    status = str(result.get("status"))
    if status == "SUCCEEDED":
        return RetrievalOutcome(
            branch.branch_id, BranchState.SUCCEEDED, tuple(result.get("candidates") or ())
        )
    if status == "NO_MATCH":
        return RetrievalOutcome(branch.branch_id, BranchState.EMPTY)
    if branch.requirement.value == "REQUIRED":
        raise _FAILURES.get(status, DependencyUnavailable)(f"required {branch.modality} failed")
    return RetrievalOutcome(branch.branch_id, BranchState.FAILED, warning_code="BRANCH_FAILED")


__all__ = [
    "LEXICAL_NO_TERMS_WARNING",
    "NO_TEXT_INDEX_WARNING",
    "SEMANTIC_CONTRACT",
    "TEXT_MODALITIES",
    "SemanticBranch",
    "ServingProfileReader",
    "TextState",
    "planner_capability",
    "query_checksum",
]
