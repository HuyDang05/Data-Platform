from copy import deepcopy

import pytest
from pydantic import ValidationError
from tests.layer4.context_evidence_composer_support import request_payload

from data_platform.layer4.context_evidence_composer.public.v1 import ComposeEvidenceRequestV1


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
