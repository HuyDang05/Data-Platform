from __future__ import annotations

import pytest

from data_platform.layer4_access.m03_structured_retriever.application.ports import (
    CuratedCallOutcome,
    CuratedCallStatus,
    CuratedPortRequest,
    StoreAccessGrant,
)
from data_platform.layer4_access.m03_structured_retriever.composition import (
    build_structured_retriever,
)
from data_platform.layer4_access.m03_structured_retriever.domain.errors import RetrievalStatus
from data_platform.layer4_access.m03_structured_retriever.public.v1 import (
    StructuredExecutionRequestV1,
)

SHA = "a" * 64
GRANT = StoreAccessGrant(roles=("curated-reader",), purpose_code="ANALYTICS_READ")


class Port:
    def __init__(self) -> None:
        self.calls = 0

    def read(self, request: CuratedPortRequest) -> CuratedCallOutcome:
        self.calls += 1
        return CuratedCallOutcome(
            CuratedCallStatus.NOT_FOUND,
            request.request_id,
            request.correlation_id,
            request.organization_id,
            request.scope_key,
        )


def execution_request() -> StructuredExecutionRequestV1:
    return StructuredExecutionRequestV1.model_validate(
        {
            "request_id": "req",
            "correlation_id": "corr",
            "plan_id": "plan",
            "step": {
                "step_id": "step",
                "necessity": "REQUIRED",
                "on_failure": "FAIL_PLAN",
                "binding_ref": "binding",
                "timeout_ms": 100,
            },
            "policy": {"id": "policy", "version": "1", "checksum": SHA},
            "authorization": {
                "principal_id": "principal",
                "organization_id": "org",
                "purpose_code": "support",
                "policy": {"id": "policy", "version": "1", "checksum": SHA},
                "permitted_scope_keys": ["scope"],
                "mandatory_filter_dimensions": ["ORGANIZATION", "SCOPE"],
            },
            "binding": {
                "binding_ref": "binding",
                "organization_id": "org",
                "scope_key": "scope",
                "selector_mode": "CURRENT",
                "manifest_id": "manifest",
                "manifest_version": 1,
                "manifest_checksum": SHA,
                "receipt_id": "receipt",
                "receipt_checksum": SHA,
                "projection_version": 1,
            },
            "structured_query": {"query_kind": "GET_ENTITY", "entity_id": "e"},
            "capability": {
                "producer": {"id": "l3", "version": "1", "checksum": SHA},
                "state": "AVAILABLE",
                "query_families": ["GET_ENTITY"],
                "selector_modes": ["CURRENT"],
                "filter_proofs": [
                    {
                        "dimension": "ORGANIZATION",
                        "status": "SUPPORTED",
                        "enforcement_stage": "PRE_LIMIT_PAGE",
                    },
                    {
                        "dimension": "SCOPE",
                        "status": "SUPPORTED",
                        "enforcement_stage": "PRE_LIMIT_PAGE",
                    },
                ],
                "max_limit": 10,
            },
            "budget": {"remaining_deadline_ms": 100, "page_size": 10},
        }
    )


@pytest.mark.integration
def test_default_disabled_is_zero_call_and_all_flags_enable_one_call() -> None:
    port = Port()
    blocked = build_structured_retriever(port).retrieve(execution_request())
    assert blocked.status is RetrievalStatus.DEPENDENCY_NOT_READY and port.calls == 0
    facade = build_structured_retriever(
        port,
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        l3_contract_accepted=True,
    )
    ungranted = facade.retrieve(execution_request())
    assert ungranted.status is RetrievalStatus.ACCESS_DENIED and port.calls == 0
    enabled = facade.retrieve(execution_request(), store_access=GRANT)
    assert enabled.status is RetrievalStatus.NO_MATCH and port.calls == 1
    public = facade.execute(execution_request(), store_access=GRANT)
    assert public.status == "NO_MATCH_IN_AUTHORIZED_SNAPSHOT" and public.port_call_count == 1
