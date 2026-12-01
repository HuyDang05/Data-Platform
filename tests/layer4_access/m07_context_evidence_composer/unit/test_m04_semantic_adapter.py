from copy import deepcopy

import pytest

from data_platform.layer4_access.m07_context_evidence_composer.domain import CompositionError
from data_platform.layer4_access.m07_context_evidence_composer.infrastructure.m04_semantic import (
    adapt_m04,
)
from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposeEvidenceRequestV1,
)
from tests.layer4_access.support.context_evidence_composer_support import request_payload, sha


def _hybrid() -> ComposeEvidenceRequestV1:
    payload = request_payload(include_lineage=False)
    payload["plan"]["step_ids"] = ["semantic"]
    payload["branch_outcomes"] = [
        {
            "step_id": "semantic",
            "ordinal": 1,
            "modality": "HYBRID",
            "necessity": "REQUIRED",
            "on_failure": "FAIL_PLAN",
            "binding_ref": "binding-a",
            "producer_contract": "data-platform.l4.m04.semantic-result.v1",
            "producer_schema_version": "1.0",
            "producer_contract_checksum": sha("7"),
            "status": "SUCCEEDED",
            "safe_code": None,
            "result": {"fusion": {"owner": "L4_M04_RRF_V1", "k": 60, "applied_once": True}},
        }
    ]
    return ComposeEvidenceRequestV1.model_validate(payload)


def test_hybrid_requires_single_m04_fusion_proof() -> None:
    value = _hybrid()
    assert adapt_m04(value, value.branch_outcomes[0]).successful
    payload = deepcopy(value.model_dump(mode="json"))
    payload["branch_outcomes"][0]["result"]["fusion"]["owner"] = "M07"
    bad = ComposeEvidenceRequestV1.model_validate(payload)
    with pytest.raises(CompositionError):
        adapt_m04(bad, bad.branch_outcomes[0])
