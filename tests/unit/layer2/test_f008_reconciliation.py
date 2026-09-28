"""US1: event identity must match the exact ProcessingPlan version."""

from __future__ import annotations

from uuid import uuid4

import pytest

from data_platform.layer2.contracts.errors import Layer2Error, Layer2ErrorCode
from data_platform.layer2.domain.inbox import parse_published_event
from data_platform.layer2.domain.processing_run import reconcile_handoff
from unit.layer2.conftest_f008 import valid_plan_document, valid_published_event


@pytest.mark.unit
def test_matching_sql_handoff_reconciles() -> None:
    event = parse_published_event(valid_published_event())
    plan = valid_plan_document()

    reconciled = reconcile_handoff(event, plan)

    assert reconciled.tenant_id == plan.tenant_id
    assert reconciled.asset_id == plan.asset_id
    assert reconciled.processing_plan_version == 1
    assert reconciled.catalog_fqn == plan.catalog_ref.catalog_fqn


@pytest.mark.unit
def test_asset_id_mismatch_is_rejected() -> None:
    payload = valid_published_event()
    payload["asset_id"] = str(uuid4())
    event = parse_published_event(payload)

    with pytest.raises(Layer2Error) as error:
        reconcile_handoff(event, valid_plan_document())
    assert error.value.code == Layer2ErrorCode.L2_ASSET_ID_MISMATCH
