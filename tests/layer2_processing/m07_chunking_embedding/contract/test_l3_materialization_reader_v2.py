"""Producer contract for ``ChunkEmbeddingMaterializationReaderV2`` (consumer: L3-M02)."""

from __future__ import annotations

import base64
from hashlib import sha256

import pytest
from pydantic import ValidationError

from data_platform.layer2_processing.m07_chunking_embedding.domain.canonicalization import (
    collection_root,
)
from data_platform.layer2_processing.m07_chunking_embedding.domain.lexical import LexicalProfile
from data_platform.layer2_processing.m07_chunking_embedding.public.v2 import (
    ChunkMaterializationPageV2,
    EmbeddingRowPageV2,
    LexicalProfileMaterializationV2,
    MaterializationPayloadV2,
    MaterializationReadError,
    chunk_set_root,
    dense_collection_root,
    lexical_collection_root,
    lexical_profile_root,
    verify_dense_values,
    vocabulary_root,
)
from tests.layer2_processing.m07_chunking_embedding.contract.materialization_fixtures import (
    ORG,
    SECRET_PII,
    M07Run,
    authorization,
    build_m07_run,
    request,
)


@pytest.fixture(scope="module")
def run() -> M07Run:
    return build_m07_run()


def _all_chunk_items(run: M07Run, chunk_set_id: str, root: str, limit: int = 500) -> list:
    items: list = []
    cursor = None
    while True:
        page = run.reader.read_chunk_page(
            request(
                "READ_CHUNK_PAGE",
                chunk_set_id,
                root,
                expected_collection_root=root,
                cursor=cursor,
                limit=limit,
            )
        )
        items.extend(page.items)
        cursor = page.next_cursor
        if cursor is None:
            return items


@pytest.mark.contract
def test_public_root_functions_equal_the_owner_algorithms() -> None:
    checksums = [sha256(str(index).encode()).hexdigest() for index in range(5)]
    assert lexical_collection_root(checksums) == collection_root("lexical-vectors", checksums)
    assert dense_collection_root(checksums) == collection_root("dense-vectors", checksums)
    assert chunk_set_root(checksums[:3], ["x", "y"]) == collection_root(
        "chunk-set", [*checksums[:3], "excluded:x", "excluded:y"]
    )
    profile = LexicalProfile("a" * 64, 1.2, 0.75, 7, 12.428571, ("b:x_y", "w:x"), (2, 5))
    assert (
        lexical_profile_root(
            analyzer_root=profile.analyzer_root,
            k1=profile.k1,
            b=profile.b,
            document_count=profile.document_count,
            average_length=profile.average_length,
            vocabulary_root_value=vocabulary_root(list(profile.terms), [2, 5]),
        )
        == profile.fingerprint
    )


@pytest.mark.contract
def test_chunk_pages_reproduce_the_published_root_and_open_post_mask_text(run: M07Run) -> None:
    for chunk_set_id, root in run.chunk_sets:
        items = _all_chunk_items(run, chunk_set_id, root, limit=1)
        assert [item.ordinal for item in items] == sorted(item.ordinal for item in items)
        for item in items:
            payload = run.reader.open_masked_text(
                request(
                    "OPEN_MASKED_TEXT",
                    chunk_set_id,
                    root,
                    chunk_id=item.chunk_id,
                    payload_ref=item.masked_text_ref,
                )
            )
            assert isinstance(payload, MaterializationPayloadV2)
            text = payload.text()
            assert sha256(text.encode()).hexdigest() == item.text_checksum
            assert not any(secret in text for secret in SECRET_PII)
            assert item.citation_map["rendered_text_checksum"] == item.text_checksum
            assert item.classification == "INTERNAL"
            assert item.asset_id and item.document_id and item.document_type


@pytest.mark.contract
def test_dense_and_lexical_rows_reproduce_owner_collection_roots(run: M07Run) -> None:
    dense_id, dense_root = run.dense["embedding_set_id"], run.dense["collection_root"]
    dense_set = run.reader.resolve_embedding_set(
        request("RESOLVE_EMBEDDING_SET", dense_id, dense_root, expected_collection_root=dense_root)
    )
    assert (dense_set.kind, dense_set.dimension) == ("DENSE", 1024)
    page = run.reader.read_embedding_page(
        request(
            "READ_EMBEDDING_PAGE",
            dense_id,
            dense_root,
            expected_collection_root=dense_root,
            expected_profile_root=dense_set.profile_root,
        )
    )
    assert isinstance(page, EmbeddingRowPageV2) and len(page.items) == dense_set.vector_count
    assert dense_collection_root([row.row_checksum for row in page.items]) == dense_root
    for row in page.items:
        payload = run.reader.open_dense_payload(
            request(
                "OPEN_DENSE_PAYLOAD",
                dense_id,
                dense_root,
                expected_profile_root=dense_set.profile_root,
                chunk_id=row.chunk_id,
                payload_ref=row.payload_ref,
            )
        )
        assert payload.payload_checksum == row.vector_checksum
        verify_dense_values(payload.dense_values(), 1024)

    lexical_id, lexical_root = run.lexical["embedding_set_id"], run.lexical["collection_root"]
    lexical_set = run.reader.resolve_embedding_set(
        request(
            "RESOLVE_EMBEDDING_SET", lexical_id, lexical_root, expected_collection_root=lexical_root
        )
    )
    rows = run.reader.read_embedding_page(
        request(
            "READ_EMBEDDING_PAGE",
            lexical_id,
            lexical_root,
            expected_collection_root=lexical_root,
            expected_profile_root=lexical_set.profile_root,
        )
    ).items
    assert lexical_collection_root([row.vector_checksum for row in rows]) == lexical_root
    profile = run.reader.read_lexical_profile(
        request(
            "READ_LEXICAL_PROFILE",
            lexical_id,
            lexical_root,
            expected_profile_root=lexical_set.profile_root,
        )
    )
    assert isinstance(profile, LexicalProfileMaterializationV2)
    assert len(profile.terms) == lexical_set.dimension
    assert all(
        weight.term_id < len(profile.terms) for row in rows for weight in row.term_weights or ()
    )


@pytest.mark.contract
@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("expected_artifact_checksum", "0" * 64, "L2-M07-MATERIALIZATION-BINDING-MISMATCH"),
        ("artifact_version", 2, "L2-M07-MATERIALIZATION-NOT-FOUND"),
        ("organization_id", "org-b", "L2-M07-MATERIALIZATION-NOT-FOUND"),
    ],
)
def test_wrong_tenant_version_or_checksum_fails_closed(
    run: M07Run, field: str, value: object, code: str
) -> None:
    chunk_set_id, root = run.chunk_sets[0]
    arguments = {"expected_collection_root": root}
    if field == "organization_id":
        bad = request("READ_CHUNK_PAGE", chunk_set_id, root, organization_id="org-b", **arguments)
    elif field == "artifact_version":
        bad = request("READ_CHUNK_PAGE", chunk_set_id, root, artifact_version=2, **arguments)
    else:
        bad = request("READ_CHUNK_PAGE", chunk_set_id, str(value), **arguments)
    with pytest.raises(MaterializationReadError) as error:
        run.reader.read_chunk_page(bad)
    assert error.value.code == code


@pytest.mark.contract
def test_foreign_cursor_wrong_payload_ref_and_profile_mismatch_fail_closed(run: M07Run) -> None:
    first_id, first_root = run.chunk_sets[0]
    page = run.reader.read_chunk_page(
        request("READ_CHUNK_PAGE", first_id, first_root, expected_collection_root=first_root)
    )
    dense_id, dense_root = run.dense["embedding_set_id"], run.dense["collection_root"]
    dense_profile = run.dense["profile_fingerprint"]
    lexical_id, lexical_root = run.lexical["embedding_set_id"], run.lexical["collection_root"]
    dense_page = run.reader.read_embedding_page(
        request(
            "READ_EMBEDDING_PAGE",
            dense_id,
            dense_root,
            expected_collection_root=dense_root,
            expected_profile_root=dense_profile,
            limit=1,
        )
    )
    assert dense_page.next_cursor is not None
    with pytest.raises(MaterializationReadError) as cursor_error:
        run.reader.read_embedding_page(
            request(
                "READ_EMBEDDING_PAGE",
                lexical_id,
                lexical_root,
                expected_collection_root=lexical_root,
                expected_profile_root=run.lexical["profile_fingerprint"],
                cursor=dense_page.next_cursor,
            )
        )
    assert cursor_error.value.code == "L2-M07-MATERIALIZATION-CURSOR-INVALID"
    with pytest.raises(MaterializationReadError):
        run.reader.open_masked_text(
            request(
                "OPEN_MASKED_TEXT",
                first_id,
                first_root,
                chunk_id=page.items[0].chunk_id,
                payload_ref="m07-chunk-text:" + "0" * 64,
            )
        )
    with pytest.raises(MaterializationReadError) as profile_error:
        run.reader.read_embedding_page(
            request(
                "READ_EMBEDDING_PAGE",
                dense_id,
                dense_root,
                expected_collection_root=dense_root,
                expected_profile_root="f" * 64,
            )
        )
    assert profile_error.value.code == "L2-M07-MATERIALIZATION-BINDING-MISMATCH"


@pytest.mark.contract
def test_corrupt_owner_rows_fail_root_verification() -> None:
    run = build_m07_run()
    chunk_set_id, root = run.chunk_sets[0]
    store = run.uow.store
    chunk_id = next(iter(store.get("chunk_sets", ORG, chunk_set_id)["chunk_ids"]))
    row = store.collections["chunks"][(ORG, chunk_id)]
    row["chunk"]["content_checksum"] = "0" * 64
    with pytest.raises(MaterializationReadError) as error:
        run.reader.read_chunk_page(
            request("READ_CHUNK_PAGE", chunk_set_id, root, expected_collection_root=root)
        )
    assert error.value.code == "L2-M07-MATERIALIZATION-ROOT-MISMATCH"

    dense_id, dense_root = run.dense["embedding_set_id"], run.dense["collection_root"]
    shard = next(
        value
        for (org, key), value in store.collections["shards"].items()
        if key.startswith("dense:")
    )
    first = next(iter(shard["vectors"]))
    raw = bytearray(base64.b64decode(shard["vectors"][first]))
    raw[0] ^= 0x01
    shard["vectors"][first] = base64.b64encode(bytes(raw)).decode("ascii")
    with pytest.raises(MaterializationReadError) as dense_error:
        run.reader.resolve_embedding_set(
            request(
                "RESOLVE_EMBEDDING_SET", dense_id, dense_root, expected_collection_root=dense_root
            )
        )
    assert dense_error.value.code == "L2-M07-MATERIALIZATION-ROOT-MISMATCH"


@pytest.mark.contract
def test_consumer_identity_purpose_and_unknown_fields_are_strict(run: M07Run) -> None:
    with pytest.raises(ValidationError):
        authorization().model_validate(
            {**authorization().model_dump(), "consumer_module": "L4-PLANNER"}
        )
    with pytest.raises(ValidationError):
        request("READ_CHUNK_PAGE", "x", "a" * 64)  # missing expected_collection_root
    with pytest.raises(ValidationError):
        ChunkMaterializationPageV2.model_validate({"contract": "unknown"})
    with pytest.raises(ValidationError):
        request(
            "READ_CHUNK_PAGE",
            "x",
            "a" * 64,
            expected_collection_root="a" * 64,
            authorization=authorization("org-b"),
        )
