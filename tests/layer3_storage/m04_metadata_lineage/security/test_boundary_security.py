import json

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m04_metadata_lineage.domain.errors import AuthorizationError
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.db.cursors import (
    CursorPayload,
    SignedCursorCodec,
)
from data_platform.layer3_storage.m04_metadata_lineage.ports.audit import require_authorized
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import StatusQueryV1
from data_platform.layer5_management.m01_management_gateway.api import _actor
from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.common.contracts import (
    Layer3ResyncRequest,
    Layer3StatusView,
)


@pytest.mark.security
def test_cursor_is_tenant_bound_and_tamper_evident() -> None:
    codec = SignedCursorCodec(b"catalog-test-key" * 3)
    token = codec.encode(CursorPayload("org-a", "LINEAGE", "edge-7"))
    with pytest.raises(ValueError, match="CURSOR_BINDING_MISMATCH"):
        codec.decode(token, "org-b", "LINEAGE")
    replacement = "A" if token[-1] != "A" else "B"
    with pytest.raises(ValueError, match="INVALID_SIGNED_CURSOR"):
        codec.decode(token[:-1] + replacement, "org-a", "LINEAGE")


@pytest.mark.security
@pytest.mark.parametrize("field", ["raw", "secret", "password", "internal_id", "vector"])
def test_public_and_gateway_contracts_reject_payload_and_internal_fields(field: str) -> None:
    with pytest.raises(ValidationError):
        StatusQueryV1.model_validate(
            {
                "organization_id": "org-a",
                "correlation_id": "corr-a",
                "principal_id": "user-a",
                "purpose_code": "OPERATIONS_STATUS",
                field: "leak",
            }
        )
    with pytest.raises(ValidationError):
        Layer3ResyncRequest.model_validate(
            {"mode": "VERIFY_ONLY", "reason_code": "OPS", field: "leak"}
        )


@pytest.mark.security
def test_status_projection_contains_safe_metadata_only() -> None:
    view = Layer3StatusView(
        capability="AVAILABLE",
        queue_depth=1,
        retryable_jobs=0,
        integrity_failures=0,
        store_health={"L3-M01": "UP"},
    )
    serialized = json.dumps(view.model_dump()).lower()
    assert all(term not in serialized for term in ("password", "connection", "raw", "vector"))


@pytest.mark.security
def test_role_and_purpose_denials_fail_closed() -> None:
    with pytest.raises(GatewayUnavailable) as denied_role:
        _actor("user-a", "VIEWER", frozenset({"OPERATOR"}))
    assert denied_role.value.status_code == 403

    class PurposeAuthorizer:
        def allowed(
            self,
            organization_id: str,
            principal_id: str,
            purpose_code: str,
            action: str,
        ) -> bool:
            del organization_id, principal_id, action
            return purpose_code == "OPERATIONS_STATUS"

    with pytest.raises(AuthorizationError):
        require_authorized(PurposeAuthorizer(), "org-a", "user-a", "EXPORT_RAW", "READ_STATUS")
