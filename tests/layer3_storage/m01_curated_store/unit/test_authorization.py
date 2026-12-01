import pytest

from data_platform.layer3_storage.m01_curated_store.application.authorization import authorize_read
from data_platform.layer3_storage.m01_curated_store.public.v1 import (
    AuthorizationContextV1,
    CurrentVisibilityV1,
)

SHA = "a" * 64


def _authorization(**updates: object) -> AuthorizationContextV1:
    values = {
        "principal_id": "user-1",
        "roles": ("curated-reader",),
        "data_scopes": ("scope-1", "pii"),
        "purpose_code": "support",
        "policy_version": "policy-1",
    }
    values.update(updates)
    return AuthorizationContextV1.model_validate(values)


def _visibility() -> CurrentVisibilityV1:
    return CurrentVisibilityV1(
        scope_key="scope-1",
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=SHA,
        receipt_id="receipt-1",
        receipt_checksum=SHA,
        projection_version=1,
    )


@pytest.mark.unit
def test_role_purpose_scope_and_pii_decision_is_explicit() -> None:
    decision = authorize_read("org-1", _authorization(), _visibility(), classification="RESTRICTED")
    assert decision.allowed and decision.value_visible
    no_pii = authorize_read(
        "org-1",
        _authorization(data_scopes=("scope-1",)),
        _visibility(),
        classification="RESTRICTED",
    )
    assert no_pii.allowed and not no_pii.value_visible


@pytest.mark.unit
def test_wrong_scope_role_or_historical_permission_is_denied() -> None:
    assert not authorize_read(
        "org-1", _authorization(roles=("guest",)), _visibility(), classification="PUBLIC"
    ).allowed
    with pytest.raises(ValueError):
        authorize_read("", _authorization(), _visibility(), classification="PUBLIC")
