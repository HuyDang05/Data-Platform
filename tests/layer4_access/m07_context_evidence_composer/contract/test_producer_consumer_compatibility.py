from copy import deepcopy

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m07_context_evidence_composer.public.v1 import (
    ComposeEvidenceRequestV1,
)
from tests.layer4_access.support.context_evidence_composer_support import request_payload


def test_request_rejects_unknown_fields_and_major_versions() -> None:
    payload = request_payload()
    payload["unknown"] = True
    with pytest.raises(ValidationError):
        ComposeEvidenceRequestV1.model_validate(payload)
    payload = deepcopy(request_payload())
    payload["schema_version"] = "2.0"
    with pytest.raises(ValidationError):
        ComposeEvidenceRequestV1.model_validate(payload)


def test_request_rejects_cross_scope_binding() -> None:
    payload = request_payload()
    payload["bindings"][0]["scope_key"] = "denied"
    with pytest.raises(ValidationError):
        ComposeEvidenceRequestV1.model_validate(payload)
