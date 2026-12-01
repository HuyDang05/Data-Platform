from data_platform.layer4_access.m07_context_evidence_composer.infrastructure.m05_graph import (
    adapt_m05,
)
from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposeEvidenceRequestV1,
)
from tests.layer4_access.support.context_evidence_composer_support import request_payload, sha


def test_missing_edge_evidence_is_context_only() -> None:
    payload = request_payload(include_lineage=False)
    payload["plan"]["step_ids"] = ["graph"]
    payload["branch_outcomes"] = [
        {
            "step_id": "graph",
            "ordinal": 1,
            "modality": "GRAPH",
            "necessity": "REQUIRED",
            "on_failure": "FAIL_PLAN",
            "binding_ref": "binding-a",
            "producer_contract": "data-platform.l4.m05.graph-result.v1",
            "producer_schema_version": "1.0",
            "producer_contract_checksum": sha("7"),
            "status": "SUCCEEDED",
            "safe_code": None,
            "result": {
                "candidates": [
                    {
                        "nodes": [
                            {
                                "artifact_id": "graph",
                                "artifact_version": 1,
                                "artifact_checksum": sha("8"),
                            }
                        ],
                        "edges": [
                            {
                                "relation_id": "r1",
                                "relation_type": "CONCERNS_ORDER",
                                "relation_version": 1,
                                "relation_checksum": sha("9"),
                                "source_stable_id": "ticket-1",
                                "target_stable_id": "order-1",
                                "evidence_reference_ids": [],
                            }
                        ],
                    }
                ]
            },
        }
    ]
    value = ComposeEvidenceRequestV1.model_validate(payload)
    batch = adapt_m05(value, value.branch_outcomes[0])
    assert batch.support_links[0].role == "CONTEXT_ONLY"
    assert "L4-M07-EDGE-EVIDENCE-MISSING" in batch.warning_codes
