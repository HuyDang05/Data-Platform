from dataclasses import asdict
from datetime import UTC, datetime, timedelta

import pytest

from data_platform.layer4_access.m01_unified_access.domain.errors import InvariantViolation
from data_platform.layer4_access.m01_unified_access.infrastructure.cursor_codec import (
    HmacCursorCodec,
)
from data_platform.layer4_access.m01_unified_access.ports import CursorClaims, CursorContext

NOW = datetime(2026, 11, 23, tzinfo=UTC)


def claims(key_id: str = "k1") -> CursorClaims:
    return CursorClaims(
        organization_id="org",
        principal_id="principal",
        purpose="SEARCH",
        policy_checksum="a" * 64,
        request_hash="b" * 64,
        snapshot_root="c" * 64,
        position=10,
        issued_at=NOW,
        expires_at=NOW + timedelta(minutes=15),
        key_id=key_id,
    )


def test_cursor_roundtrip_tamper_expiry_and_rotation() -> None:
    codec = HmacCursorCodec({"k1": b"1" * 32, "old": b"2" * 32}, "k1", now=lambda: NOW)
    token = codec.issue(claims())
    assert codec.verify(token) == claims()
    with pytest.raises(InvariantViolation):
        codec.verify(token[:-1] + ("A" if token[-1] != "A" else "B"))
    expired = HmacCursorCodec({"k1": b"1" * 32}, "k1", now=lambda: NOW + timedelta(hours=1))
    with pytest.raises(InvariantViolation, match="expired"):
        expired.verify(token)
    rotated = HmacCursorCodec({"k1": b"1" * 32, "k2": b"3" * 32}, "k2", now=lambda: NOW)
    assert rotated.verify(token).key_id == "k1"
    expected = CursorContext(
        organization_id="org",
        principal_id="principal",
        purpose="SEARCH",
        policy_checksum="a" * 64,
        request_hash="b" * 64,
        snapshot_root="c" * 64,
    )
    assert codec.verify(token, expected).position == 10
    for field in (
        "organization_id",
        "principal_id",
        "purpose",
        "policy_checksum",
        "request_hash",
        "snapshot_root",
    ):
        wrong = CursorContext(**{**asdict(expected), field: "wrong"})
        with pytest.raises(InvariantViolation, match="context"):
            codec.verify(token, wrong)
