import asyncio
import hashlib
import json
from dataclasses import asdict, replace
from datetime import timedelta

import pytest

from data_platform.layer4_access.m01_unified_access.application import ExecuteKnowledgeQuery
from data_platform.layer4_access.m01_unified_access.domain.errors import InvariantViolation
from data_platform.layer4_access.m01_unified_access.domain.snapshots import (
    SnapshotBinding,
    SnapshotSet,
)
from data_platform.layer4_access.m01_unified_access.infrastructure.cursor_codec import (
    HmacCursorCodec,
)
from data_platform.layer4_access.m01_unified_access.ports import CursorClaims, CursorContext
from tests.layer4_access.support.unified_access_support import NOW, dependencies, query


def context() -> CursorContext:
    return CursorContext("org", "principal", "SEARCH", "a" * 64, "b" * 64, "c" * 64)


def test_cursor_rejects_tamper_and_every_cross_context_reuse() -> None:
    codec = HmacCursorCodec({"k1": b"x" * 32}, "k1", now=lambda: NOW)
    expected = context()
    claims = CursorClaims(
        **asdict(expected),
        position=10,
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=5),
        key_id="k1",
    )
    token = codec.issue(claims)
    assert codec.verify(token, expected).position == 10
    with pytest.raises(InvariantViolation):
        codec.verify(token[:-1] + ("A" if token[-1] != "A" else "B"), expected)
    for field in (
        "organization_id",
        "principal_id",
        "purpose",
        "policy_checksum",
        "request_hash",
        "snapshot_root",
    ):
        with pytest.raises(InvariantViolation):
            codec.verify(token, replace(expected, **{field: "different"}))


def test_cursor_is_bound_before_planning_in_full_use_case() -> None:
    codec = HmacCursorCodec({"k1": b"x" * 32}, "k1", now=lambda: NOW)
    request = query().model_copy(update={"cursor": "placeholder"})
    material = request.model_dump(
        mode="json",
        exclude={"request_id", "correlation_id", "cursor", "deadline"},
    )
    request_hash = hashlib.sha256(
        json.dumps(material, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    snapshots = SnapshotSet.exact(
        ("scope",),
        (SnapshotBinding("org", "scope", "manifest", 1, "b" * 64, "receipt", "c" * 64),),
    )
    token = codec.issue(
        CursorClaims(
            organization_id="org",
            principal_id="principal",
            purpose="SEARCH",
            policy_checksum="a" * 64,
            request_hash=request_hash,
            snapshot_root=snapshots.root,
            position=10,
            issued_at=NOW,
            expires_at=NOW + timedelta(minutes=5),
            key_id="k1",
        )
    )
    calls: list[str] = []
    accepted = request.model_copy(update={"cursor": token})
    assert (
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls, cursor=codec)).execute(accepted, object())
        ).status
        == "ANSWERED"
    )
    calls.clear()
    reused = accepted.model_copy(update={"text_query": "different-filter-context"})
    with pytest.raises(InvariantViolation):
        asyncio.run(
            ExecuteKnowledgeQuery(dependencies(calls, cursor=codec)).execute(reused, object())
        )
    assert "plan" not in calls
