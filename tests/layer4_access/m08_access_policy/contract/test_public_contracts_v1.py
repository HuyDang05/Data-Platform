import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m08_access_policy.public.v1 import (
    PolicyDecisionV1,
    TypedGrantSetV1,
)
from tests.layer4_access.support.access_policy_support import snapshot


def test_contracts_are_strict_and_deny_has_no_authority() -> None:
    with pytest.raises(ValidationError):
        PolicyDecisionV1(
            request_id="r",
            attempt_id="a",
            policy=snapshot(),
            decision="DENY",
            reason_code="DENIED",
            effective_grants=TypedGrantSetV1(scopes=("orders",)),
            obligations=(),
        )
    with pytest.raises(ValidationError):
        TypedGrantSetV1(scopes=("x",), unexpected=True)
