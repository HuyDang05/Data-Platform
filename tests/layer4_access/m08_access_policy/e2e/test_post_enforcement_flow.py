from data_platform.layer4_access.m08_access_policy.application import enforce_post
from data_platform.layer4_access.m08_access_policy.public.v1 import RedactionActionV1
from tests.layer4_access.support.access_policy_support import CHECKSUM


def test_cp05_required_support_removal_is_insufficient() -> None:
    result = enforce_post(
        request_id="r",
        attempt_id="a",
        context_fingerprint=CHECKSUM,
        m07_contract_checksum=CHECKSUM,
        targets={"e": {"secret": "value"}},
        actions=(RedactionActionV1(target_id="e", pointer="/secret", action="DROP"),),
        required_support_removed=True,
    )
    assert result.final_status == "INSUFFICIENT"
    assert "secret" not in result.transformed_output["e"]
