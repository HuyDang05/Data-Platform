from copy import deepcopy

import pytest
from pydantic import ValidationError
from tests.layer4.context_evidence_composer_support import request_payload

from data_platform.layer4.context_evidence_composer.public.v1 import ComposeEvidenceRequestV1


@pytest.mark.parametrize("field", ["organization_id", "scope_key", "manifest_checksum"])
def test_boundary_tamper_fails_closed(field: str) -> None:
    payload = deepcopy(request_payload())
    if field == "organization_id":
        payload["bindings"][0][field] = "other-org"
    elif field == "scope_key":
        payload["bindings"][0][field] = "other-scope"
    else:
        payload["bindings"][0][field] = "invalid"
    with pytest.raises(ValidationError):
        ComposeEvidenceRequestV1.model_validate(payload)
