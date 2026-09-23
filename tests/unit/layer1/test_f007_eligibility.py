"""Publication eligibility re-check for F007 US1."""

from __future__ import annotations

import pytest

from data_platform.layer1.contracts.errors import Layer1V7ErrorCode, PublicationContractError
from data_platform.layer1.domain.publication_eligibility import (
    PublicationEligibilityInput,
    assert_publication_eligible,
    glossary_terms_approved,
    trust_state_from_annotations,
)


def _eligible(**overrides: object) -> PublicationEligibilityInput:
    payload = {
        "caller_tenant_id": "local-demo",
        "asset_tenant_id": "local-demo",
        "asset_version": 1,
        "asset_exists": True,
        "trust_state": "VERIFIED",
        "lifecycle": "ACTIVE",
        "glossary_approved": True,
        "unresolved_security_conflict": False,
        "asset_type": "TABLE",
        "mapping_supported": True,
        "allow_verified": True,
        "allow_provisional": False,
    }
    payload.update(overrides)
    return PublicationEligibilityInput(**payload)  # type: ignore[arg-type]


def test_verified_asset_is_eligible() -> None:
    assert_publication_eligible(_eligible())


def test_rejected_and_blocked_are_not_eligible() -> None:
    with pytest.raises(PublicationContractError) as rejected:
        assert_publication_eligible(_eligible(trust_state="REJECTED"))
    assert rejected.value.code == Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE.value
    with pytest.raises(PublicationContractError) as blocked:
        assert_publication_eligible(_eligible(lifecycle="BLOCKED"))
    assert blocked.value.code == Layer1V7ErrorCode.ASSET_BLOCKED.value


def test_missing_asset_version_is_not_eligible() -> None:
    with pytest.raises(PublicationContractError) as missing:
        assert_publication_eligible(_eligible(asset_version=None))
    assert missing.value.code == Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE.value


def test_unapproved_glossary_fails_before_write() -> None:
    with pytest.raises(PublicationContractError) as error:
        assert_publication_eligible(_eligible(glossary_approved=False))
    assert error.value.code == Layer1V7ErrorCode.PUBLICATION_NOT_ELIGIBLE.value


def test_recheck_helpers_detect_rejected_and_unapproved_glossary() -> None:
    assert trust_state_from_annotations(({"status": "VERIFIED", "effective": True},)) == "VERIFIED"
    assert trust_state_from_annotations(({"status": "REJECTED"},)) == "REJECTED"
    assert not glossary_terms_approved(
        ({"annotation_type": "GLOSSARY", "approved": False},),
        required=True,
    )
