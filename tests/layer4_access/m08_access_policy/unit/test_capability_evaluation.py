from data_platform.layer4_access.m08_access_policy.application import evaluate_producer_capabilities
from data_platform.layer4_access.m08_access_policy.public.v1 import FilterCapabilityProofV1
from tests.layer4_access.support.access_policy_support import CHECKSUM


def test_wrong_or_missing_stage_blocks_dispatch() -> None:
    proof = FilterCapabilityProofV1(
        request_id="r",
        attempt_id="a",
        context_fingerprint=CHECKSUM,
        producer_id="m04",
        contract_version="1.0",
        contract_checksum=CHECKSUM,
        dimension="SOURCE",
        semantic_version="1.0",
        stage="PRE_TOP_K",
        status="SUPPORTED",
        reason_code="SUPPORTED",
    )
    assert evaluate_producer_capabilities({"SOURCE": "PRE_TOP_K"}, (proof,))[0]
    assert not evaluate_producer_capabilities({"SOURCE": "PRE_PATH"}, (proof,))[0]
