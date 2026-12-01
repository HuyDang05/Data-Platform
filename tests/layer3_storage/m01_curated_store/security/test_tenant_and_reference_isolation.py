import pytest

from data_platform.layer3_storage.m01_curated_store.infrastructure.db.cursors import (
    CursorCodec,
    CursorPosition,
)


@pytest.mark.security
def test_cursor_is_bound_to_tenant_query_visibility_and_signature() -> None:
    codec = CursorCodec(b"s" * 32)
    cursor = codec.encode(CursorPosition("org-1", "query-1", "visibility-1", "object-9", 2))
    assert (
        codec.decode(
            cursor,
            organization_id="org-1",
            query_fingerprint="query-1",
            visibility_fingerprint="visibility-1",
        ).after_identity
        == "object-9"
    )
    for values in (
        ("org-2", "query-1", "visibility-1"),
        ("org-1", "query-2", "visibility-1"),
        ("org-1", "query-1", "visibility-2"),
    ):
        with pytest.raises(ValueError, match="L3-M01-CURSOR-INVALID"):
            codec.decode(
                cursor,
                organization_id=values[0],
                query_fingerprint=values[1],
                visibility_fingerprint=values[2],
            )
    with pytest.raises(ValueError, match="L3-M01-CURSOR-INVALID"):
        codec.decode(
            cursor[:-1] + "A",
            organization_id="org-1",
            query_fingerprint="query-1",
            visibility_fingerprint="visibility-1",
        )
