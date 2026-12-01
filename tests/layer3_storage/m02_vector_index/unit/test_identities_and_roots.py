from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from data_platform.layer3_storage.m02_vector_index.domain import (
    ArtifactKey,
    ChunkKey,
    ManifestKey,
    PageKey,
    ProfileKey,
    artifact_root,
    canonical_root,
    page_root,
)

SHA = "a" * 64


def _page(**overrides: object) -> str:
    values: dict[str, object] = {
        "organization_id": "org-a",
        "manifest_id": "m-1",
        "manifest_version": 1,
        "scope_key": "scope",
        "group_kind": "CHUNK_SETS",
        "artifact_id": "cs-1",
        "artifact_version": 1,
        "artifact_checksum": SHA,
        "collection_root": SHA,
        "profile_roots": {"profile_root": None},
        "page_key": "cs-1:p1",
        "page_number": 1,
        "owner_page_checksum": SHA,
        "items": [("CHUNK", "c-1", 1, SHA, "b" * 64)],
    }
    values.update(overrides)
    return page_root(**values)  # type: ignore[arg-type]


@pytest.mark.unit
def test_identities_are_immutable_tenant_scoped_and_validated() -> None:
    key = ArtifactKey("org-a", "cs-1", 1, SHA)
    with pytest.raises(FrozenInstanceError):
        key.artifact_version = 2  # type: ignore[misc]
    for bad in (
        lambda: ArtifactKey("", "cs-1", 1, SHA),
        lambda: ArtifactKey("org-a", "cs-1", 0, SHA),
        lambda: ArtifactKey("org-a", "cs-1", 1, "A" * 64),
        lambda: ChunkKey("org-a", "c", 0),
        lambda: ManifestKey("org-a", "m", 1, "x", "scope"),
        lambda: ProfileKey("org-a", "short"),
        lambda: PageKey("org-a", "m", 1, "SEMANTIC_ARTIFACTS", "a", 1, "p"),
    ):
        with pytest.raises(ValueError):
            bad()
    assert ChunkKey("org-a", "c", 1) != ChunkKey("org-b", "c", 1)


@pytest.mark.unit
def test_page_root_is_deterministic_and_binds_every_input() -> None:
    assert _page() == _page()
    for change in (
        {"organization_id": "org-b"},
        {"manifest_version": 2},
        {"group_kind": "EMBEDDING_SETS"},
        {"artifact_checksum": "c" * 64},
        {"profile_roots": {"profile_root": SHA}},
        {"page_number": 2},
        {"items": [("CHUNK", "c-1", 2, SHA, "b" * 64)]},
        {"items": [("CHUNK", "c-1", 1, SHA, "b" * 64), ("CHUNK", "c-2", 1, SHA, SHA)]},
    ):
        assert _page(**change) != _page()


@pytest.mark.unit
def test_canonical_root_sorts_keys_preserves_arrays_and_rejects_nan() -> None:
    assert canonical_root({"b": 1, "a": [1, 2]}) == canonical_root({"a": [1, 2], "b": 1})
    assert canonical_root({"a": [1, 2]}) != canonical_root({"a": [2, 1]})
    with pytest.raises(ValueError):
        canonical_root({"x": float("nan")})
    with pytest.raises(ValueError):
        canonical_root({"x": 1}, profile="L3-M02-VECTOR-ROOT-2")
    assert artifact_root(["a", "b"]) != artifact_root(["b", "a"])
