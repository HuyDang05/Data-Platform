"""Deterministic fixtures for L4-M07 tests."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposeEvidenceRequestV1,
)


def sha(char: str) -> str:
    return f"sha256:{char * 64}"


def request_payload(*, include_lineage: bool = True) -> dict[str, Any]:
    steps = ["structured"] + (["lineage"] if include_lineage else [])
    outcomes: list[dict[str, Any]] = [
        {
            "step_id": "structured",
            "ordinal": 1,
            "modality": "STRUCTURED",
            "necessity": "REQUIRED",
            "on_failure": "FAIL_PLAN",
            "binding_ref": "binding-a",
            "producer_contract": "data-platform.l4.m03.structured-result.v1",
            "producer_schema_version": "1.0",
            "producer_contract_checksum": sha("3"),
            "status": "SUCCEEDED",
            "safe_code": None,
            "result": {
                "hits": [
                    {
                        "organization_id": "org-a",
                        "scope_key": "orders",
                        "manifest_id": "manifest-a",
                        "manifest_version": 2,
                        "manifest_checksum": sha("2"),
                        "item_kind": "SEMANTIC_FACT",
                        "item_identity": "fact-order-status",
                        "item_version": 1,
                        "item_checksum": sha("4"),
                        "artifact_id": "artifact-order",
                        "artifact_version": 2,
                        "artifact_checksum": sha("5"),
                        "classification": "INTERNAL",
                        "payload": {
                            "item_type": "SEMANTIC_FACT",
                            "fact_id": "fact-order-status",
                            "fact_key": "status",
                            "value": "SHIPPED",
                            "subject_ids": ["order-1"],
                            "disposition": "ACCEPTED",
                        },
                    }
                ]
            },
        }
    ]
    if include_lineage:
        outcomes.append(
            {
                "step_id": "lineage",
                "ordinal": 2,
                "modality": "LINEAGE",
                "necessity": "REQUIRED",
                "on_failure": "FAIL_PLAN",
                "binding_ref": "binding-a",
                "producer_contract": "data-platform.l4.m06.metadata-lineage-result.v1",
                "producer_schema_version": "1.0",
                "producer_contract_checksum": sha("6"),
                "status": "SUCCEEDED_COMPLETE",
                "safe_code": None,
                "result": {
                    "chains": [
                        {
                            "chain_id": "chain-order-status",
                            "anchor": {
                                "public_id": "fact-order-status",
                                "version": 1,
                                "checksum": sha("4"),
                            },
                            "claim_kind": "ACCEPTED_FACT",
                            "completeness": "COMPLETE",
                            "nodes": [],
                            "edges": [],
                            "missing_link_codes": [],
                        }
                    ]
                },
            }
        )
    return {
        "contract": "data-platform.l4.m07.compose-request.v1",
        "schema_version": "1.0",
        "request_id": "request-1",
        "correlation_id": "correlation-1",
        "plan": {
            "contract": "data-platform.l4.m02.retrieval-plan.v1",
            "schema_version": "1.0",
            "plan_id": "plan-1",
            "fingerprint": sha("1"),
            "organization_id": "org-a",
            "policy": {"id": "policy", "version": 1, "checksum": sha("a")},
            "step_ids": steps,
            "planner_status": "PLANNED",
        },
        "authorization": {
            "principal_id": "principal-1",
            "organization_id": "org-a",
            "purpose_code": "SUPPORT",
            "policy": {"id": "policy", "version": 1, "checksum": sha("a")},
            "permitted_scope_keys": ["orders"],
            "obligation_codes": ["MASK_PII"],
        },
        "bindings": [
            {
                "binding_ref": "binding-a",
                "organization_id": "org-a",
                "scope_key": "orders",
                "selector_mode": "CURRENT",
                "manifest_id": "manifest-a",
                "manifest_version": 2,
                "manifest_checksum": sha("2"),
                "receipt_id": "receipt-a",
                "receipt_checksum": sha("b"),
            }
        ],
        "branch_outcomes": outcomes,
        "rule_profile": {"id": "claim-support", "version": 1, "checksum": sha("c")},
        "template_profile": {"id": "finite-statements", "version": 1, "checksum": sha("d")},
        "remaining_deadline_ms": 2500,
    }


def request(*, include_lineage: bool = True) -> ComposeEvidenceRequestV1:
    return ComposeEvidenceRequestV1.model_validate(
        deepcopy(request_payload(include_lineage=include_lineage))
    )
