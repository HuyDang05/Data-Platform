"""Validate, gate, read once (with bounded retry), and atomically admit graph paths."""

from __future__ import annotations

from dataclasses import dataclass

from ..domain.bindings import SnapshotBinding
from ..domain.candidates import candidate_from_path, deduplicate
from ..domain.capabilities import FilterProof, GraphCapability, validate_proofs
from ..domain.errors import GraphRetrieverError, IntegrityError, ReasonCode
from ..domain.execution import ResultStatus, RetrievalResult
from ..domain.topology import GraphNode, GraphPath, StoredEdge
from ..domain.values import (
    Authorization,
    Directive,
    ExecutionBudget,
    MembershipState,
    QueryFamily,
)
from .ports import (
    Cancellation,
    Clock,
    GraphReadProtocol,
    GraphReadRequest,
    GraphReadStatus,
    TelemetrySink,
)


@dataclass(frozen=True, slots=True)
class GraphExecution:
    request_id: str
    correlation_id: str
    organization_id: str
    authorization: Authorization
    binding: SnapshotBinding
    directive: Directive
    filter_proofs: tuple[FilterProof, ...]
    capability: GraphCapability
    budget: ExecutionBudget


class RetrieveGraph:
    def __init__(
        self,
        port: GraphReadProtocol,
        clock: Clock,
        cancellation: Cancellation,
        telemetry: TelemetrySink,
    ) -> None:
        self._port = port
        self._clock = clock
        self._cancellation = cancellation
        self._telemetry = telemetry

    def execute(self, execution: GraphExecution) -> RetrievalResult:
        started = self._clock.monotonic_ms()
        try:
            self._validate_context(execution)
            validate_proofs(execution.filter_proofs)
            execution.capability.assert_executable(
                execution.filter_proofs, has_cursor=execution.budget.cursor is not None
            )
        except GraphRetrieverError as error:
            return self._failure(error, attempts=0, calls=0)
        if self._cancellation.cancelled():
            return self._failure(GraphRetrieverError(ReasonCode.CANCELLED), attempts=0, calls=0)
        if self._deadline_exhausted(execution, started):
            return self._failure(
                GraphRetrieverError(ReasonCode.DEADLINE_EXCEEDED), attempts=0, calls=0
            )
        request = GraphReadRequest(
            execution.organization_id,
            execution.correlation_id,
            execution.authorization,
            execution.binding,
            execution.directive,
            execution.budget.max_depth,
            execution.budget.limit,
            execution.budget.cursor,
            min(execution.budget.timeout_ms, execution.budget.remaining_deadline_ms),
        )
        attempts = 0
        calls = 0
        while True:
            if self._cancellation.cancelled():
                return self._failure(
                    GraphRetrieverError(ReasonCode.CANCELLED), attempts=attempts, calls=calls
                )
            if self._deadline_exhausted(execution, started):
                return self._failure(
                    GraphRetrieverError(ReasonCode.DEADLINE_EXCEEDED),
                    attempts=attempts,
                    calls=calls,
                )
            attempts += 1
            calls += 1
            try:
                outcome = self._port.read(request)
            except Exception:
                outcome = None
            if outcome is not None and (outcome.status != "UNAVAILABLE" or not outcome.retryable):
                break
            if attempts > execution.budget.max_transient_retries:
                retry_error = GraphRetrieverError(ReasonCode.DEPENDENCY_UNAVAILABLE, retryable=True)
                return self._failure(retry_error, attempts=attempts, calls=calls)
        if self._cancellation.cancelled() or self._deadline_exhausted(execution, started):
            code = (
                ReasonCode.CANCELLED
                if self._cancellation.cancelled()
                else ReasonCode.DEADLINE_EXCEEDED
            )
            return self._failure(GraphRetrieverError(code), attempts=attempts, calls=calls)
        if outcome.status != "READY":
            return self._producer_failure(outcome.status, attempts, calls, outcome.retryable)
        try:
            paths = self._paths(execution, outcome.nodes, outcome.edges, outcome.paths)
            if len(paths) > execution.budget.limit:
                raise IntegrityError()
            candidates = deduplicate(tuple(candidate_from_path(path) for path in paths))
        except (ValueError, IntegrityError):
            return self._failure(IntegrityError(), attempts=attempts, calls=calls)
        if not candidates:
            return RetrievalResult(
                ResultStatus.NO_MATCH, "READY", attempt_count=attempts, graph_call_count=calls
            )
        warnings: tuple[str, ...] = ()
        if any(item.evidence_completeness.value != "COMPLETE" for item in candidates):
            warnings = (ReasonCode.EDGE_EVIDENCE_GAP.value,)
        self._telemetry.record(
            "graph_retrieval_completed",
            {
                "attempt_count": attempts,
                "graph_call_count": calls,
                "candidate_count": len(candidates),
            },
        )
        return RetrievalResult(
            ResultStatus.SUCCEEDED,
            "READY",
            candidates,
            attempts,
            calls,
            outcome.next_cursor,
            warning_codes=warnings,
        )

    @staticmethod
    def _validate_context(execution: GraphExecution) -> None:
        if execution.organization_id != execution.authorization.organization_id:
            raise GraphRetrieverError(ReasonCode.TENANT_MISMATCH)
        if execution.organization_id != execution.binding.organization_id:
            raise GraphRetrieverError(ReasonCode.TENANT_MISMATCH)
        if execution.binding.scope_key not in execution.authorization.permitted_scope_keys:
            raise GraphRetrieverError(ReasonCode.ACCESS_DENIED)

    def _deadline_exhausted(self, execution: GraphExecution, started: int) -> bool:
        return self._clock.monotonic_ms() - started >= execution.budget.remaining_deadline_ms

    @staticmethod
    def _paths(
        execution: GraphExecution,
        nodes: tuple[GraphNode, ...],
        edges: tuple[StoredEdge, ...],
        paths: tuple[GraphPath, ...],
    ) -> tuple[GraphPath, ...]:
        allowed_entities = set(execution.directive.entity_types)
        allowed_relations = set(execution.directive.relation_types)
        expected_membership = (
            MembershipState.CURRENT
            if execution.binding.mode.value == "CURRENT"
            else MembershipState.HISTORICAL
        )
        if execution.directive.query_family is QueryFamily.NEIGHBORS:
            if paths:
                raise IntegrityError()
            by_id = {node.stable_id: node for node in nodes}
            if len(by_id) != len(nodes):
                raise IntegrityError()
            anchor_id = execution.directive.anchor.stable_id
            converted = []
            for edge in edges:
                # A neighbour path starts at the anchor whatever the stored edge direction is:
                # an incoming edge (ticket RAISED_BY customer) is walked in REVERSE.
                if edge.source_stable_id == anchor_id:
                    ends = (edge.source_stable_id, edge.target_stable_id)
                elif edge.target_stable_id == anchor_id:
                    ends = (edge.target_stable_id, edge.source_stable_id)
                else:
                    raise IntegrityError()
                try:
                    converted.append(GraphPath((by_id[ends[0]], by_id[ends[1]]), (edge,)))
                except KeyError as error:
                    raise IntegrityError() from error
            paths = tuple(converted)
        elif nodes or edges:
            raise IntegrityError()
        for path in paths:
            if len(path.edges) > execution.budget.max_depth:
                raise IntegrityError()
            if any(node.entity_type not in allowed_entities for node in path.nodes):
                raise IntegrityError()
            if any(edge.relation_type not in allowed_relations for edge in path.edges):
                raise IntegrityError()
            if any(node.membership_state is not expected_membership for node in path.nodes):
                raise IntegrityError()
            if any(edge.membership_state is not expected_membership for edge in path.edges):
                raise IntegrityError()
            admitted = path.admit()
            first = path.nodes[0]
            if first.stable_id != execution.directive.anchor.stable_id:
                raise IntegrityError()
            target = execution.directive.target
            if target is not None and path.nodes[-1].stable_id != target.stable_id:
                raise IntegrityError()
            if execution.directive.direction.value == "OUTGOING" and any(
                edge.traversal_orientation.value != "FORWARD" for edge in admitted
            ):
                raise IntegrityError()
            if execution.directive.direction.value == "INCOMING" and any(
                edge.traversal_orientation.value != "REVERSE" for edge in admitted
            ):
                raise IntegrityError()
        return paths

    @staticmethod
    def _producer_failure(
        status: GraphReadStatus, attempts: int, calls: int, retryable: bool
    ) -> RetrievalResult:
        mapping = {
            "DENIED": (ResultStatus.DENIED, ReasonCode.ACCESS_DENIED),
            "NOT_READY": (ResultStatus.NOT_READY, ReasonCode.CAPABILITY_NOT_READY),
            "UNAVAILABLE": (ResultStatus.FAILED, ReasonCode.DEPENDENCY_UNAVAILABLE),
        }
        result_status, code = mapping.get(
            status, (ResultStatus.FAILED, ReasonCode.DEPENDENCY_UNAVAILABLE)
        )
        error = GraphRetrieverError(code, retryable=retryable)
        return RetrievalResult(
            result_status,
            status,
            attempt_count=attempts,
            graph_call_count=calls,
            error_code=error.code,
            error_message=error.safe_message,
        )

    @staticmethod
    def _failure(error: GraphRetrieverError, *, attempts: int, calls: int) -> RetrievalResult:
        statuses = {
            ReasonCode.CAPABILITY_NOT_READY: ResultStatus.NOT_READY,
            ReasonCode.FILTER_UNSUPPORTED: ResultStatus.POLICY_FILTER_UNSUPPORTED,
            ReasonCode.RELATION_PATH_UNSUPPORTED: ResultStatus.UNSUPPORTED_RELATION_PATH,
            ReasonCode.VISIBILITY_MISMATCH: ResultStatus.VISIBILITY_MISMATCH,
            ReasonCode.TENANT_MISMATCH: ResultStatus.TENANT_MISMATCH,
            ReasonCode.INTEGRITY_MISMATCH: ResultStatus.INTEGRITY_MISMATCH,
            ReasonCode.EDGE_EVIDENCE_GAP: ResultStatus.EVIDENCE_GAP,
            ReasonCode.CURSOR_INVALID: ResultStatus.CURSOR_INVALID,
            ReasonCode.DEADLINE_EXCEEDED: ResultStatus.DEADLINE_EXCEEDED,
            ReasonCode.BUDGET_EXHAUSTED: ResultStatus.BUDGET_EXHAUSTED,
            ReasonCode.CANCELLED: ResultStatus.CANCELLED,
            ReasonCode.ACCESS_DENIED: ResultStatus.DENIED,
            ReasonCode.DEPENDENCY_UNAVAILABLE: ResultStatus.FAILED,
        }
        return RetrievalResult(
            statuses[error.code],
            "NOT_CALLED" if calls == 0 else "UNAVAILABLE",
            attempt_count=attempts,
            graph_call_count=calls,
            error_code=error.code,
            error_message=error.safe_message,
        )


__all__ = ["GraphExecution", "RetrieveGraph"]
