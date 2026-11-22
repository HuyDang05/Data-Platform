"""Disabled-by-default composition for the stateless L4-M06 boundary."""

from dataclasses import dataclass
from typing import Any

from .public.v1.authority import SnapshotAuthorityRequestV1, SnapshotAuthorityResultV1
from .public.v1.common import OwnerCategory, Retryability, SafeErrorV1, VersionedRefV1
from .public.v1.execution import MetadataLineageExecutionV1
from .public.v1.result import MetadataLineageResultV1, ResultStatus


def _policy(value: Any) -> VersionedRefV1:
    policy_id = getattr(value, "id", None) or value.policy_id
    return VersionedRefV1(id=policy_id, version=value.version, checksum=value.checksum)


def _error(
    code: str,
    owner: OwnerCategory = "L3_M04",
    retry: Retryability = "RETRY_AFTER_DEPENDENCY_READY",
) -> SafeErrorV1:
    return SafeErrorV1(code=code, retryability=retry, owner_category=owner)


@dataclass(frozen=True, slots=True)
class MetadataLineageRetrieverFacade:
    authority_enabled: bool = False
    catalog_enabled: bool = False
    lineage_enabled: bool = False
    revalidation_enabled: bool = False

    def authority(self, request: SnapshotAuthorityRequestV1) -> SnapshotAuthorityResultV1:
        enabled = (
            self.revalidation_enabled
            if request.operation == "REVALIDATE"
            else self.authority_enabled
        )
        if not enabled:
            return SnapshotAuthorityResultV1(
                request_id=request.request_id,
                correlation_id=request.correlation_id,
                operation=request.operation,
                status="NOT_READY",
                policy_ref=_policy(request.authorization.policy),
                binding=None,
                safe_error=_error("L4-M06-CAPABILITY-NOT-READY"),
                attempt_count=0,
                port_call_count=0,
            )
        return SnapshotAuthorityResultV1(
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            operation=request.operation,
            status="NOT_READY",
            policy_ref=_policy(request.authorization.policy),
            binding=None,
            safe_error=_error("L4-M06-ADAPTER-NOT-WIRED"),
            attempt_count=0,
            port_call_count=0,
        )

    def execute(self, request: MetadataLineageExecutionV1) -> MetadataLineageResultV1:
        enabled = (
            self.catalog_enabled if request.operation == "READ_CATALOG" else self.lineage_enabled
        )
        status: ResultStatus
        if request.operation == "READ_CATALOG":
            status = "POLICY_FILTER_UNSUPPORTED" if not enabled else "STORE_UNAVAILABLE"
            code = "L4-M06-POLICY-FILTER-UNSUPPORTED" if not enabled else "L4-M06-ADAPTER-NOT-WIRED"
        else:
            status = "STORE_UNAVAILABLE"
            code = "L4-M06-CAPABILITY-NOT-READY" if not enabled else "L4-M06-ADAPTER-NOT-WIRED"
        return MetadataLineageResultV1(
            request_id=request.request_id,
            correlation_id=request.correlation_id,
            plan_id=request.plan_id,
            step_id=request.step_id,
            operation=request.operation,
            status=status,
            policy_ref=_policy(request.authorization.policy),
            binding_ref=request.binding.binding_ref,
            catalog_items=(),
            chains=(),
            next_cursor=None,
            warning_code=code,
            safe_error=_error(code),
            attempt_count=0,
            port_call_count=0,
            page_count=0,
        )


def build_metadata_lineage_retriever(
    *,
    authority_enabled: bool = False,
    catalog_enabled: bool = False,
    lineage_enabled: bool = False,
    revalidation_enabled: bool = False,
) -> MetadataLineageRetrieverFacade:
    return MetadataLineageRetrieverFacade(
        authority_enabled, catalog_enabled, lineage_enabled, revalidation_enabled
    )


__all__ = ["MetadataLineageRetrieverFacade", "build_metadata_lineage_retriever"]
