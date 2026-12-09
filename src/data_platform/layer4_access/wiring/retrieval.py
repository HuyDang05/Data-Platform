"""M01 ``RetrieverRegistry`` over the real L4-M03 structured and L4-M06 lineage retrievers.

STRUCTURED
    The planned exact anchor (``ent_…``) is read as the canonical entity, the accepted facts
    about it (``LIST_FACTS subject_id``) and the curated source records behind it
    (``LIST_ENTITY_RECORDS``): the entity alone carries no business attributes in the curated
    store. The calls share the branch; their hits are merged into one public M03 result.
LINEAGE
    Depends on its structured step. Each traceable hit (fact, record, document element) of that
    step, up to the planned fan-out, is traced through M06 against the same binding and the chains
    are merged into one public M06 result. Entities and relations have no claim-specific lineage
    rule yet and are not traced (their assertions stay unsupported).

A REQUIRED branch that fails raises the matching M01 error (it cannot be projected as an answer);
an OPTIONAL branch reports FAILED. Store calls are blocking and run off the event loop.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from typing import Any

from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DeadlineExceeded,
    DependencyUnavailable,
    SnapshotUnavailable,
)
from data_platform.layer4_access.m01_unified_access.domain.outcomes import BranchState, Requirement
from data_platform.layer4_access.m01_unified_access.domain.snapshots import SnapshotSet
from data_platform.layer4_access.m01_unified_access.ports.planner import PlanBranch
from data_platform.layer4_access.m01_unified_access.ports.policy import AuthorizedContext
from data_platform.layer4_access.m01_unified_access.ports.retrievers import (
    RetrievalOutcome,
    RetrieverPort,
)
from data_platform.layer4_access.m03_structured_retriever.application.ports import StoreAccessGrant
from data_platform.layer4_access.m03_structured_retriever.composition import (
    StructuredRetrieverFacade,
)
from data_platform.layer4_access.m03_structured_retriever.public.v1.retrieval import (
    StructuredExecutionRequestV1,
    StructuredRetrievalResultV1,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.composition import (
    MetadataLineageRetrieverFacade,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1.execution import (
    MetadataLineageExecutionV1,
)

from .grant import PlannedStep, RequestGrant


def _sha(label: str) -> str:
    return hashlib.sha256(label.encode()).hexdigest()


STRUCTURED_CONTRACT = "data-platform.l4.m03.structured-result.v1"
LINEAGE_CONTRACT = "data-platform.l4.m06.metadata-lineage-result.v1"
_CURATED_FAMILIES = [
    "GET_ENTITY",
    "LIST_RECORDS",
    "LIST_FACTS",
    "LIST_DOCUMENT_ELEMENTS",
    "LIST_MEMBERS",
    "LIST_RELATIONS",
    "LIST_ENTITY_RECORDS",
]
_STRUCTURED_FAILURES: dict[str, type[Exception]] = {
    "ACCESS_DENIED": AccessDenied,
    "SNAPSHOT_MISMATCH": SnapshotUnavailable,
    "DEADLINE_EXCEEDED": DeadlineExceeded,
}
#: Structured hit kind -> (M06 reference kind, claim kind).
_TRACEABLE = {
    "SEMANTIC_FACT": ("FACT", "SEMANTIC_FACT"),
    "CURATED_RECORD": ("RECORD", "MONGO_RECORD"),
    "DOCUMENT_ELEMENT": ("DOCUMENT_ELEMENT", "PDF_CITATION"),
}
_LINEAGE_PRODUCER = {
    "id": "data-platform.l3.m04.lineage-read.v1",
    "version": 1,
    "checksum": _sha("data-platform.l3.m04.lineage-read.v1"),
}
_DEFAULT_FAN_OUT = 5
#: Source records read per entity (a customer is named by many order records).
ENTITY_RECORDS = 5


def _step(branch: PlanBranch) -> Any:
    planned = branch.opaque
    if not isinstance(planned, PlannedStep):
        raise DependencyUnavailable("branch was not planned by the Layer 4 planner")
    return planned.step


def _grant(context: AuthorizedContext) -> RequestGrant:
    if not isinstance(context.opaque, RequestGrant):
        raise AccessDenied("authorized context was not issued by the policy port")
    return context.opaque


def _remaining_ms(deadline_monotonic: float) -> int:
    return max(1, int((deadline_monotonic - time.monotonic()) * 1000))


class StructuredBranch:
    def __init__(self, facade: StructuredRetrieverFacade) -> None:
        self._facade = facade

    async def execute(
        self,
        branch: PlanBranch,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
        deadline_monotonic: float,
    ) -> RetrievalOutcome:
        del snapshots
        grant = _grant(context)
        step = _step(branch)
        binding = grant.binding_by_ref(step.binding_ref)
        roles = grant.store_roles
        access = (
            StoreAccessGrant(roles.curated, grant.store_purpose, roles.pii)
            if roles.curated
            else None
        )
        entity_id = step.input_anchor_id
        page = step.limits.page_size or 20
        queries = (
            ({"query_kind": "GET_ENTITY", "entity_id": entity_id}, min(page, 5)),
            ({"query_kind": "LIST_FACTS", "subject_id": entity_id}, min(max(page, 1), 50)),
            # The source records behind the entity (status, totals, contact): what it IS.
            ({"query_kind": "LIST_ENTITY_RECORDS", "entity_id": entity_id}, ENTITY_RECORDS),
        )
        # The three reads are independent: issued together, the step costs one WAN round trip
        # to the curated store instead of three (results keep the query order).
        results: list[StructuredRetrievalResultV1] = list(
            await asyncio.gather(
                *(
                    asyncio.to_thread(
                        self._facade.execute,
                        self._request(grant, step, binding, query, size, deadline_monotonic),
                        store_access=access,
                    )
                    for query, size in queries
                )
            )
        )
        merged = _merge_structured(step, binding.binding_ref, results)
        grant.results[step.step_id] = merged
        return _outcome(branch, merged, _STRUCTURED_FAILURES)

    @staticmethod
    def _request(
        grant: RequestGrant,
        step: Any,
        binding: Any,
        query: dict[str, Any],
        size: int,
        deadline_monotonic: float,
    ) -> StructuredExecutionRequestV1:
        policy = {
            "id": grant.context.policy_id,
            "version": str(grant.context.policy_revision),
            "checksum": grant.policy_checksum,
        }
        proof = {"status": "SUPPORTED", "enforcement_stage": "PRE_LIMIT_PAGE"}
        return StructuredExecutionRequestV1.model_validate(
            {
                "request_id": grant.context.request_id,
                "correlation_id": grant.correlation_id,
                "plan_id": grant.plan.plan.plan_id,
                "step": {
                    "step_id": step.step_id,
                    "necessity": step.necessity,
                    "on_failure": step.on_failure,
                    "binding_ref": binding.binding_ref,
                    "timeout_ms": step.timeout_ms,
                },
                "policy": policy,
                "authorization": {
                    "principal_id": grant.context.principal_id,
                    "organization_id": grant.context.organization_id,
                    "purpose_code": grant.context.purpose,
                    "policy": policy,
                    "permitted_scope_keys": list(grant.context.scopes),
                    "mandatory_filter_dimensions": ["ORGANIZATION", "SCOPE"],
                },
                "binding": {
                    "binding_ref": binding.binding_ref,
                    "organization_id": binding.organization_id,
                    "scope_key": binding.scope_key,
                    "selector_mode": binding.selector_mode,
                    "manifest_id": binding.manifest_id,
                    "manifest_version": binding.manifest_version,
                    "manifest_checksum": binding.manifest_checksum,
                    "receipt_id": binding.receipt_id,
                    "receipt_checksum": binding.receipt_checksum,
                    "projection_version": binding.store_projection_versions["L3-M01"],
                },
                "structured_query": query,
                "capability": {
                    "producer": {
                        "id": "data-platform.l3.m01.curated-read.v1",
                        "version": "1",
                        "checksum": _sha("data-platform.l3.m01.curated-read.v1"),
                    },
                    "state": "AVAILABLE",
                    "query_families": _CURATED_FAMILIES,
                    "selector_modes": ["CURRENT"],
                    "filter_proofs": [
                        {"dimension": "ORGANIZATION", **proof},
                        {"dimension": "SCOPE", **proof},
                    ],
                    "max_limit": 100,
                },
                "budget": {
                    # Steps run one after another under the request deadline (M01 bounds each);
                    # the planner's per-step share is an estimate, not a cut-off: a slow read
                    # must not fail the answer while the request still has time.
                    "remaining_deadline_ms": _remaining_ms(deadline_monotonic),
                    "page_size": size,
                },
            }
        )


def _merge_structured(
    step: Any, binding_ref: str, results: list[StructuredRetrievalResultV1]
) -> dict[str, Any]:
    """One public M03 result for the branch: the union of hits, or the first failure."""
    failures = [
        item
        for item in results
        if item.status not in {"SUCCEEDED", "NO_MATCH_IN_AUTHORIZED_SNAPSHOT"}
    ]
    if failures:
        failed: dict[str, Any] = failures[0].model_dump(mode="json")
        return failed
    hits: dict[str, Any] = {}
    for item in results:
        for hit in item.hits:
            hits.setdefault(hit.item_identity, hit.model_dump(mode="json"))
    warnings = sorted({item.warning_code for item in results if item.warning_code})
    base: dict[str, Any] = results[0].model_dump(mode="json")
    base.update(
        status="SUCCEEDED" if hits else "NO_MATCH_IN_AUTHORIZED_SNAPSHOT",
        hits=list(hits.values()),
        warning_code=warnings[0] if warnings else None,
        error=None,
        port_call_count=1,
        page_count=1,
        step_id=step.step_id,
        binding_ref=binding_ref,
    )
    return base


def _outcome(
    branch: PlanBranch, result: dict[str, Any], failures: dict[str, type[Exception]]
) -> RetrievalOutcome:
    status = str(result.get("status"))
    items = tuple(result.get("hits") or result.get("chains") or ())
    if status in {"SUCCEEDED", "SUCCEEDED_COMPLETE", "SUCCEEDED_PARTIAL"}:
        return RetrievalOutcome(branch.branch_id, BranchState.SUCCEEDED, items)
    if status in {"NO_MATCH_IN_AUTHORIZED_SNAPSHOT", "NOT_FOUND", "REFERENCE_MISSING"}:
        return RetrievalOutcome(branch.branch_id, BranchState.EMPTY)
    if branch.requirement is Requirement.REQUIRED:
        raise failures.get(status, DependencyUnavailable)(f"required {branch.modality} failed")
    return RetrievalOutcome(branch.branch_id, BranchState.FAILED, warning_code="BRANCH_FAILED")


class LineageBranch:
    def __init__(
        self, facade: MetadataLineageRetrieverFacade, fan_out: int = _DEFAULT_FAN_OUT
    ) -> None:
        self._facade = facade
        self._fan_out = fan_out

    async def execute(
        self,
        branch: PlanBranch,
        context: AuthorizedContext,
        snapshots: SnapshotSet,
        deadline_monotonic: float,
    ) -> RetrievalOutcome:
        del snapshots
        grant = _grant(context)
        step = _step(branch)
        binding = grant.binding_by_ref(step.binding_ref)
        producer_hits: list[dict[str, Any]] = []
        for dependency in step.depends_on:
            produced = grant.results.get(dependency) or {}
            if produced.get("binding_ref") == binding.binding_ref:
                producer_hits.extend(produced.get("hits") or ())
        fan_out = min(self._fan_out, step.limits.fan_out or self._fan_out)
        traceable = [hit for hit in producer_hits if hit.get("item_kind") in _TRACEABLE][:fan_out]
        chains: list[dict[str, Any]] = []
        statuses: list[str] = []
        for hit in traceable:
            reference_kind, claim_kind = _TRACEABLE[hit["item_kind"]]
            request = MetadataLineageExecutionV1.model_validate(
                {
                    "request_id": grant.context.request_id,
                    "correlation_id": grant.correlation_id,
                    "plan_id": grant.plan.plan.plan_id,
                    "step_id": step.step_id,
                    "necessity": step.necessity,
                    "on_failure": step.on_failure,
                    "operation": "TRACE_LINEAGE",
                    "authorization": grant.m06_authorization(),
                    "binding": binding.model_dump(),
                    "directive": {
                        "directive_kind": "LINEAGE",
                        "reference": {
                            "kind": reference_kind,
                            "public_id": hit["item_identity"][:512],
                            "version": hit["item_version"],
                            "checksum": hit["item_checksum"],
                            "artifact_id": hit["artifact_id"],
                            "artifact_version": hit["artifact_version"],
                            "artifact_checksum": hit["artifact_checksum"],
                        },
                        "claim_kind": claim_kind,
                        "direction": "UPSTREAM",
                        "max_depth": 4,
                        "max_edges": min(12, step.limits.lineage_max_edges or 12),
                        "limit": min(100, step.limits.lineage_limit or 100),
                    },
                    "filter_proofs": [
                        {
                            "dimension": dimension,
                            "state": "SUPPORTED_PRE_READ",
                            "producer_ref": _LINEAGE_PRODUCER,
                        }
                        for dimension in ("ORGANIZATION", "SCOPE")
                    ],
                    "capability": {
                        "producer_ref": _LINEAGE_PRODUCER,
                        "state": "AVAILABLE",
                        "supported_operations": ["TRACE_LINEAGE"],
                        "supported_selector_modes": ["CURRENT"],
                        "supported_anchor_kinds": ["FACT", "RECORD", "DOCUMENT_ELEMENT"],
                        "cursor_profile": "DISABLED",
                    },
                    "budget": {
                        "remaining_deadline_ms": _remaining_ms(deadline_monotonic),
                        "port_timeout_ms": 5000,
                        "max_attempts": 1,
                        "max_calls": 2,
                        "max_pages": 1,
                    },
                }
            )
            result = await asyncio.to_thread(self._facade.execute, request)
            statuses.append(result.status)
            chains.extend(chain.model_dump(mode="json") for chain in result.chains)
        merged = _merge_lineage(step, binding.binding_ref, statuses, chains, grant)
        grant.results[step.step_id] = merged
        return _outcome(branch, merged, {"DENIED": AccessDenied, "REVOKED": SnapshotUnavailable})


def _merge_lineage(
    step: Any,
    binding_ref: str,
    statuses: list[str],
    chains: list[dict[str, Any]],
    grant: RequestGrant,
) -> dict[str, Any]:
    blocking = [
        status
        for status in statuses
        if status not in {"SUCCEEDED_COMPLETE", "SUCCEEDED_PARTIAL", "REFERENCE_MISSING"}
    ]
    if blocking:
        status = blocking[0]
    elif not chains:
        status = "NOT_FOUND"
    elif all(chain.get("completeness") == "COMPLETE" for chain in chains):
        status = "SUCCEEDED_COMPLETE"
    else:
        status = "SUCCEEDED_PARTIAL"
    success = status in {"SUCCEEDED_COMPLETE", "SUCCEEDED_PARTIAL"}
    return {
        "contract": LINEAGE_CONTRACT,
        "schema_version": "1.0",
        "request_id": grant.context.request_id,
        "correlation_id": grant.correlation_id,
        "plan_id": grant.plan.plan.plan_id,
        "step_id": step.step_id,
        "operation": "TRACE_LINEAGE",
        "status": status,
        "binding_ref": binding_ref,
        "catalog_items": [],
        "chains": chains if success else [],
        "next_cursor": None,
        "port_call_count": min(len(statuses), 3),
        "page_count": 1 if statuses else 0,
    }


class Layer4RetrieverRegistry:
    def __init__(
        self,
        structured: StructuredBranch | None,
        lineage: LineageBranch | None,
        semantic: RetrieverPort | None = None,
        graph: RetrieverPort | None = None,
    ) -> None:
        self._by_modality: dict[str, RetrieverPort] = {}
        if structured is not None:
            self._by_modality["STRUCTURED"] = structured
        if lineage is not None:
            self._by_modality["LINEAGE"] = lineage
        if semantic is not None:
            self._by_modality["LEXICAL"] = semantic
            self._by_modality["DENSE"] = semantic
        if graph is not None:
            self._by_modality["GRAPH"] = graph

    def register_graph(self, graph: RetrieverPort) -> None:
        """Add the graph retriever once L3-M03 recovers after start-up."""
        self._by_modality["GRAPH"] = graph

    def for_modality(self, modality: str) -> RetrieverPort | None:
        return self._by_modality.get(modality)


__all__ = [
    "LINEAGE_CONTRACT",
    "STRUCTURED_CONTRACT",
    "Layer4RetrieverRegistry",
    "LineageBranch",
    "StructuredBranch",
]
