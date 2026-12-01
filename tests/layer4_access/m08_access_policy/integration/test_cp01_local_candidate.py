from data_platform.layer4_access.m08_access_policy.application import enforce_post
from data_platform.layer4_access.m08_access_policy.public.v1 import RedactionActionV1
from tests.layer4_access.support.access_policy_support import CHECKSUM


def test_cp01_post_is_local_candidate_only() -> None:
    result = enforce_post(
        request_id="r",
        attempt_id="a",
        context_fingerprint=CHECKSUM,
        m07_contract_checksum=CHECKSUM,
        targets={"e": {"phone": "12345678"}},
        actions=(
            RedactionActionV1(
                target_id="e", pointer="/phone", action="MASK", method_ref="last4-v1"
            ),
        ),
    )
    assert result.transformed_output == {"e": {"phone": "***5678"}}
    assert result.final_status == "ANSWERED"
