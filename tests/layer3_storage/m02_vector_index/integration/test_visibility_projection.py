"""Atomic current/historical projection and concurrent stale CAS (SQLite twin)."""

from __future__ import annotations

import pytest
from sqlalchemy import select

from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import MEMBERSHIPS
from tests.layer3_storage.support.vector_index_support import build_pipeline


@pytest.mark.integration
def test_v1_to_v2_switch_is_atomic_and_history_stays_pinned() -> None:
    pipeline = build_pipeline()
    v1_sets = pipeline.run.chunk_sets
    pipeline.materialize("manifest-1", 1)
    first = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert first.status == "APPLIED"
    pipeline.materialize("manifest-2", 2, chunk_sets=v1_sets[:2])
    applied = pipeline.activate("manifest-2", 2, expected_previous=1, expected_projection=1)
    assert applied.status == "APPLIED" and applied.projection_version == 2
    with pipeline.sessions() as session:
        rows = session.execute(select(MEMBERSHIPS.c.manifest_version, MEMBERSHIPS.c.state)).all()
    assert {state for version, state in rows if version == 1} == {"HISTORICAL"}
    assert {state for version, state in rows if version == 2} == {"CURRENT"}


@pytest.mark.integration
def test_concurrent_commands_one_wins_and_head_never_regresses() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    pipeline.materialize("manifest-2", 2)
    winner = pipeline.activate("manifest-2", 2, expected_previous=None, expected_projection=0)
    loser = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert winner.status == "APPLIED"
    assert loser.status == "FAILED" and loser.error.code == "L3-M02-VISIBILITY-CONFLICT"
    regression = pipeline.activate(
        "manifest-1", 1, expected_previous=2, expected_projection=1, command_id="regress"
    )
    assert regression.status == "FAILED" and regression.error.code == "L3-M02-HEAD-REGRESSION"
    with pipeline.sessions() as session:
        current = set(
            session.execute(
                select(MEMBERSHIPS.c.manifest_version).where(MEMBERSHIPS.c.state == "CURRENT")
            ).scalars()
        )
    assert current == {2}
