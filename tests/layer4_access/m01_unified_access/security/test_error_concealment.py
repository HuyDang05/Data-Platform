from uuid import UUID

import pytest

from data_platform.layer4_access.m01_unified_access.application.mapping import map_error
from data_platform.layer4_access.m01_unified_access.domain.errors import (
    AccessDenied,
    DependencyUnavailable,
)
from tests.layer4_access.support.unified_access_support import NOW


@pytest.mark.parametrize(
    "error",
    [
        AccessDenied("scope customer-secret exists in manifest v9"),
        DependencyUnavailable("postgres://admin:secret@10.0.0.7 traceback"),
        RuntimeError("stack frame /srv/private.py:99"),
    ],
)
def test_safe_errors_conceal_topology_policy_and_stack_details(error: Exception) -> None:
    envelope = map_error(
        error,
        correlation_id=UUID("22222222-2222-4222-8222-222222222222"),
        now=NOW,
    )
    serialized = envelope.model_dump_json()
    for forbidden in ("customer-secret", "manifest v9", "postgres", "10.0.0.7", "traceback"):
        assert forbidden not in serialized
    assert envelope.details is None
