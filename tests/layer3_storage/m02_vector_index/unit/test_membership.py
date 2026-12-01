from __future__ import annotations

from datetime import UTC, datetime

import pytest
from sqlalchemy import select

from data_platform.layer3_storage.m02_vector_index.domain import (
    CurrentScopeProjection,
    HeadRegression,
    ManifestBinding,
    MembershipState,
    VectorMembership,
    VisibilityConflict,
    activate_head,
    revoke_head,
)
from data_platform.layer3_storage.m02_vector_index.domain.membership import transition
from data_platform.layer3_storage.m02_vector_index.infrastructure.db.models import MEMBERSHIPS
from tests.layer3_storage.support.vector_index_support import build_pipeline

NOW = datetime(2026, 11, 20, tzinfo=UTC)


def _manifest(version: int) -> ManifestBinding:
    return ManifestBinding("org-a", "scope", f"m-{version}", version, "a" * 64, NOW, "c")


def _member(
    version: int, state: MembershipState = MembershipState.MATERIALIZED
) -> VectorMembership:
    return VectorMembership("org-a", f"m-{version}", version, "CHUNK", "c-1", 1, "cs", 1, state)


@pytest.mark.unit
def test_activation_successor_history_and_revoke_transitions() -> None:
    projection, changed = activate_head(
        None,
        _manifest(1),
        (_member(1),),
        receipt_id="r1",
        receipt_checksum="b" * 64,
        expected_previous_manifest_version=None,
        expected_projection_version=0,
        correlation_id="c",
        now=NOW,
    )
    assert projection.projection_version == 1 and changed[0].state is MembershipState.CURRENT
    successor, after = activate_head(
        projection,
        _manifest(2),
        (changed[0], _member(2)),
        receipt_id="r2",
        receipt_checksum="b" * 64,
        expected_previous_manifest_version=1,
        expected_projection_version=1,
        correlation_id="c",
        now=NOW,
    )
    assert [item.state for item in after] == [MembershipState.HISTORICAL, MembershipState.CURRENT]
    revoked, gone = revoke_head(successor, after, expected_projection_version=2, now=NOW)
    assert revoked.revoked_at == NOW and gone[1].state is MembershipState.REVOKED
    assert gone[0].state is MembershipState.HISTORICAL
    with pytest.raises(VisibilityConflict):
        transition(MembershipState.REVOKED, MembershipState.CURRENT)


@pytest.mark.unit
def test_stale_head_regression_and_projection_cas_are_rejected() -> None:
    current = CurrentScopeProjection(
        "org-a", "scope", "m-2", 2, "a" * 64, "r", "b" * 64, 3, NOW, "c"
    )
    with pytest.raises(VisibilityConflict):
        activate_head(
            current,
            _manifest(3),
            (),
            receipt_id="r",
            receipt_checksum="b" * 64,
            expected_previous_manifest_version=2,
            expected_projection_version=2,
            correlation_id="c",
            now=NOW,
        )
    with pytest.raises(VisibilityConflict):
        activate_head(
            current,
            _manifest(3),
            (),
            receipt_id="r",
            receipt_checksum="b" * 64,
            expected_previous_manifest_version=1,
            expected_projection_version=3,
            correlation_id="c",
            now=NOW,
        )
    with pytest.raises(HeadRegression):
        activate_head(
            current,
            _manifest(1),
            (),
            receipt_id="r",
            receipt_checksum="b" * 64,
            expected_previous_manifest_version=2,
            expected_projection_version=3,
            correlation_id="c",
            now=NOW,
        )


@pytest.mark.unit
def test_completed_receipt_is_required_and_verified_by_m04() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    result = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert result.status == "APPLIED"
    pipeline2 = build_pipeline()
    pipeline2.materialize("manifest-1", 1)
    pipeline2.m04.complete("manifest-1", 1)
    pipeline2.m04.receipts["receipt:manifest-1:v1"]["state"] = "IN_PROGRESS"
    from data_platform.layer3_storage.m02_vector_index.public.v1 import VectorVisibilityCommandV1
    from tests.layer3_storage.support.vector_index_support import ORG, SCOPE, manifest_checksum, sha

    command = VectorVisibilityCommandV1(
        command_id="activate-x",
        command_checksum=sha("x"),
        organization_id=ORG,
        correlation_id="c",
        action="ACTIVATE_HEAD",
        scope_key=SCOPE,
        manifest_id="manifest-1",
        manifest_version=1,
        manifest_checksum=manifest_checksum("manifest-1", 1),
        receipt_id="receipt:manifest-1:v1",
        receipt_checksum=sha("receipt:manifest-1:v1"),
        expected_projection_version=0,
        issued_at=NOW,
    )
    denied = pipeline2.vector.visibility.apply(command)
    assert denied.status == "FAILED" and denied.error.code == "L3-M02-RECEIPT-MISMATCH"
    with pipeline2.sessions() as session:
        states = set(session.execute(select(MEMBERSHIPS.c.state)).scalars())
    assert states == {"MATERIALIZED"}


@pytest.mark.unit
def test_partially_materialized_manifest_cannot_become_current() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1, embeddings=False)
    lexical = pipeline.tasks("manifest-1", 1)[-2]
    source = pipeline.vector.materializer._pages  # type: ignore[union-attr]
    pipeline.vector.write.write(next(source.pages(lexical.route())))  # page 1 of 2 only
    result = pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    assert result.status == "FAILED" and result.error.code == "L3-M02-MANIFEST-NOT-VERIFIED"
