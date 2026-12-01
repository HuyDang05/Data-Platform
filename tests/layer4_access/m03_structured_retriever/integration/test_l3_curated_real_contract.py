"""L4-M03 over the public L3-M01 read contract (scripted owner port, real DTOs, real facade)."""

from __future__ import annotations

from typing import Any

import pytest

from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    CuratedReadRequestV1,
    CuratedReadResponseV1,
)
from data_platform.layer4_access.m03_structured_retriever.application.ports import StoreAccessGrant
from data_platform.layer4_access.m03_structured_retriever.composition import (
    build_structured_retriever,
)
from data_platform.layer4_access.m03_structured_retriever.infrastructure.l3_curated import (
    L3CuratedReadAdapter,
)
from data_platform.layer4_access.m03_structured_retriever.public.v1 import (
    StructuredExecutionRequestV1,
)

pytestmark = pytest.mark.integration
SHA = "a" * 64
GRANT = StoreAccessGrant(roles=("curated-reader",), purpose_code="ANALYTICS_READ")


def _element(order: int) -> dict[str, Any]:
    return {
        "body": {
            "item_type": "DOCUMENT_ELEMENT",
            "row_key": f"doc-1:el-{order}",
            "item_version": 1,
            "item_checksum": "b" * 64,
            "classification": {"level": "INTERNAL", "binding_ref": "cls-1"},
            "evidence_reference_ids": ["ev-1"],
            "source_reference_ids": ["src-1"],
            "document_id": "doc-1",
            "element_id": f"el-{order}",
            "reading_order": order,
            "role": "PARAGRAPH",
            "page_number": 3,
            "text": f"Lỗi phần cứng trong 30 ngày được đổi trả ({order})",
            "text_checksum": "c" * 64,
            "citation_locator": {"page": 3, "span": "88-176"},
        },
        "membership": {
            "scope_key": "scope",
            "manifest_id": "manifest",
            "manifest_version": 1,
            "manifest_checksum": SHA,
            "state": "CURRENT",
        },
        "artifact_id": "artifact-1",
        "artifact_version": 2,
        "artifact_checksum": "d" * 64,
    }


class OwnerPort:
    """Scripted public L3-M01 read port."""

    def __init__(self, result: CuratedReadResponseV1 | Exception) -> None:
        self.result = result
        self.requests: list[CuratedReadRequestV1] = []

    def read(self, request: CuratedReadRequestV1) -> CuratedReadResponseV1:
        self.requests.append(request)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result


def _response(items: int = 2, cursor: str | None = None) -> CuratedReadResponseV1:
    return CuratedReadResponseV1.model_validate(
        {
            "organization_id": "org",
            "correlation_id": "corr",
            "status": "OK",
            "items": [_element(order) for order in range(1, items + 1)],
            "next_cursor": cursor,
        }
    )


def _request(selector: str = "CURRENT") -> StructuredExecutionRequestV1:
    binding: dict[str, Any] = {
        "binding_ref": "binding",
        "organization_id": "org",
        "scope_key": "scope",
        "selector_mode": selector,
        "manifest_id": "manifest",
        "manifest_version": 1,
        "manifest_checksum": SHA,
        "receipt_id": "receipt",
        "receipt_checksum": SHA,
        "projection_version": 1,
    }
    if selector == "PINNED_MANIFEST":
        binding["historical_access_reason"] = "complaint-audit"
    proof = {"status": "SUPPORTED", "enforcement_stage": "PRE_LIMIT_PAGE"}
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
                "timeout_ms": 1000,
            },
            "policy": {"id": "policy", "version": "1", "checksum": SHA},
            "authorization": {
                "principal_id": "agent-1",
                "organization_id": "org",
                "purpose_code": "SUPPORT",
                "policy": {"id": "policy", "version": "1", "checksum": SHA},
                "permitted_scope_keys": ["scope"],
                "mandatory_filter_dimensions": ["ORGANIZATION", "SCOPE"],
            },
            "binding": binding,
            "structured_query": {"query_kind": "LIST_DOCUMENT_ELEMENTS", "document_id": "doc-1"},
            "capability": {
                "producer": {"id": "l3-m01", "version": "1", "checksum": SHA},
                "state": "AVAILABLE",
                "query_families": ["LIST_DOCUMENT_ELEMENTS"],
                "selector_modes": ["CURRENT", "PINNED_MANIFEST"],
                "filter_proofs": [
                    {"dimension": "ORGANIZATION", **proof},
                    {"dimension": "SCOPE", **proof},
                ],
                "max_limit": 10,
            },
            "budget": {"remaining_deadline_ms": 1000, "page_size": 2},
        }
    )


def _facade(port: OwnerPort) -> Any:
    return build_structured_retriever(
        L3CuratedReadAdapter(port, accepted_producer_contract=True),
        m02_contract_accepted=True,
        m08_contract_accepted=True,
        l3_contract_accepted=True,
    )


def test_store_roles_purpose_and_pii_scope_come_from_the_grant() -> None:
    port = OwnerPort(_response())
    _facade(port).execute(_request(), store_access=GRANT)
    sent = port.requests[0]
    assert sent.authorization.roles == ("curated-reader",)
    assert sent.authorization.purpose_code == "ANALYTICS_READ"
    assert sent.authorization.data_scopes == ("scope",)
    assert sent.visibility.mode == "CURRENT" and sent.visibility.projection_version == 1

    steward = StoreAccessGrant(("curated-auditor",), "ANALYTICS_READ", pii=True)
    _facade(port).execute(_request(), store_access=steward)
    assert port.requests[-1].authorization.data_scopes == ("scope", "pii")


def test_public_result_is_lossless_including_document_text() -> None:
    result = _facade(OwnerPort(_response())).execute(_request(), store_access=GRANT)
    assert result.status == "SUCCEEDED" and result.warning_code is None
    first = result.hits[0]
    assert first.payload.item_type == "DOCUMENT_ELEMENT"
    assert first.payload.text.startswith("Lỗi phần cứng trong 30 ngày")
    assert first.payload.citation_locator == {"page": 3, "span": "88-176"}
    assert (first.item_version, first.artifact_version) == (1, 2)
    assert first.classification.binding_ref == "cls-1"


def test_a_full_page_with_more_matches_is_a_warning_not_an_integrity_failure() -> None:
    result = _facade(OwnerPort(_response(cursor="owner-cursor"))).execute(
        _request(), store_access=GRANT
    )
    assert result.status == "SUCCEEDED" and len(result.hits) == 2
    assert result.warning_code == "L4-M03-MORE-RESULTS-AVAILABLE"
    assert result.next_cursor is None  # never forwarded in the single-page profile


def test_empty_owner_page_is_no_match() -> None:
    result = _facade(OwnerPort(_response(items=0))).execute(_request(), store_access=GRANT)
    assert result.status == "NO_MATCH_IN_AUTHORIZED_SNAPSHOT" and not result.hits


def test_pinned_selector_uses_pinned_visibility() -> None:
    port = OwnerPort(_response())
    _facade(port).execute(_request("PINNED_MANIFEST"), store_access=GRANT)
    visibility = port.requests[0].visibility
    assert visibility.mode == "PINNED_MANIFEST"
    assert visibility.historical_access_reason == "complaint-audit"


@pytest.mark.parametrize(
    ("error", "status", "retryable"),
    [
        (PermissionError("L3-M01-FORBIDDEN"), "ACCESS_DENIED", False),
        (ValueError("L3-M01-VISIBILITY-MISMATCH"), "SNAPSHOT_MISMATCH", True),
        (ValueError("database exploded with secret dsn"), "DEPENDENCY_FAILED", True),
        (ConnectionError("pooler down"), "DEPENDENCY_FAILED", True),
    ],
)
def test_owner_refusals_are_typed_and_failures_are_concealed(
    error: Exception, status: str, retryable: bool
) -> None:
    result = _facade(OwnerPort(error)).execute(_request(), store_access=GRANT)
    assert result.status == status and not result.hits
    assert result.error is not None and result.error.retryable is retryable
    assert "secret" not in result.model_dump_json() and "pooler" not in result.model_dump_json()


def test_without_a_grant_the_store_is_never_called() -> None:
    port = OwnerPort(_response())
    result = _facade(port).execute(_request())
    assert result.status == "ACCESS_DENIED" and port.requests == []
