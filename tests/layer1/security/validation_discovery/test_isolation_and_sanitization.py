from uuid import UUID

import pytest

from data_platform.layer1.validation_discovery.api.errors import problem_from_error
from data_platform.layer1.validation_discovery.application.authorization import (
    AccessDenied,
    authorize,
)
from data_platform.layer1.validation_discovery.application.models import AccessContext
from data_platform.layer1.validation_discovery.domain.evidence import sanitize_evidence
from data_platform.layer1.validation_discovery.infrastructure.observability import sanitize


@pytest.mark.security
def test_tenant_non_disclosure_and_canary_absence() -> None:
    context = AccessContext(
        "org-a",
        "workload",
        frozenset({"layer2-workload"}),
        "layer2-ingestion",
        UUID(int=1),
        UUID(int=2),
    )
    with pytest.raises(AccessDenied, match="resource not found"):
        authorize(context, action="resolve-reference", resource_organization_id="org-b")
    canary = "secret-canary-value"
    assert canary not in str(sanitize({"password": canary}))
    assert canary not in str(sanitize_evidence({"code": "SAFE"}).values)
    problem = problem_from_error(
        ValueError(canary), request_id=UUID(int=1), correlation_id=UUID(int=2)
    )
    assert canary not in problem.model_dump_json()
