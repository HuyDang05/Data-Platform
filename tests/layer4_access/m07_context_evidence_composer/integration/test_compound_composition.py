from copy import deepcopy

from data_platform.layer4_access.m07_context_evidence_composer import (
    build_context_evidence_composer,
)
from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposeEvidenceRequestV1,
)
from tests.layer4_access.support.context_evidence_composer_support import (
    request,
    request_payload,
    sha,
)


def test_compound_context_is_supported_deterministic_and_provisional() -> None:
    facade = build_context_evidence_composer(enabled=True)
    first = facade.compose(request())
    assert all(
        facade.compose(request()).output_fingerprint == first.output_fingerprint for _ in range(10)
    )
    assert first.content_status == "ANSWERED"
    assert first.model_dump().get("client_safe") is None


def test_material_fact_conflict_preserves_both_sides() -> None:
    payload = request_payload()
    second = deepcopy(payload["branch_outcomes"][0]["result"]["hits"][0])
    second["item_identity"] = "fact-order-status-2"
    second["item_checksum"] = sha("e")
    second["artifact_id"] = "artifact-order-2"
    second["artifact_checksum"] = sha("f")
    second["payload"]["fact_id"] = "fact-order-status-2"
    second["payload"]["value"] = "CANCELLED"
    payload["branch_outcomes"][0]["result"]["hits"].append(second)
    context = build_context_evidence_composer(enabled=True).compose(
        ComposeEvidenceRequestV1.model_validate(payload)
    )
    assert len(context.assertions) == 2
    assert len(context.conflicts) == 1
    assert context.conflicts[0].material is True
    assert len(context.conflicts[0].assertion_ids) == 2
