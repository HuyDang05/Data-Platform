# ruff: noqa: ANN001

import json

import pytest

from data_platform.layer2_processing.m01_processing_workflow.domain import QuarantineError
from data_platform.layer2_processing.m01_processing_workflow.infrastructure.messaging import (
    deserialize_message,
)


@pytest.mark.parametrize(
    "key", ["raw_payload", "content", "bytes", "records", "secret", "credential"]
)
def test_prohibited_canaries_are_rejected(key) -> None:
    payload = {"schema_version": "1.0", "message_type": "WORKFLOW_CONTROL_COMMAND", key: "canary"}
    with pytest.raises(QuarantineError, match="PROHIBITED"):
        deserialize_message(json.dumps(payload).encode())
