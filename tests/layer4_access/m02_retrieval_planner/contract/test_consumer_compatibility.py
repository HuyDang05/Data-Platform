from __future__ import annotations

from data_platform.layer4_access.m02_retrieval_planner.public.v1 import (
    PlanningDecisionV1,
    PlanningRequestV1,
    RetrievalPlanV1,
    RetrievalStepV1,
)


def test_registered_consumers_have_required_boundary_fields() -> None:
    assert {"organization_id", "authorization", "snapshot_bindings", "capabilities"} <= set(
        PlanningRequestV1.model_fields
    )
    assert {"status", "reason_code", "owner_category", "retryability", "plan"} <= set(
        PlanningDecisionV1.model_fields
    )
    assert {"bindings", "steps", "policy", "fingerprint"} <= set(RetrievalPlanV1.model_fields)
    assert {"modality", "necessity", "depends_on", "on_failure"} <= set(
        RetrievalStepV1.model_fields
    )
