from __future__ import annotations

import pytest

from data_platform.layer3_storage.m02_vector_index.domain import (
    Forbidden,
    LexicalProfile,
    QueryInvalid,
    authorize_search,
    effective_classifications,
    validate_dense_query,
    validate_lexical_query,
)
from data_platform.layer3_storage.m02_vector_index.public.v1 import SearchFilterV1
from tests.layer3_storage.support.vector_index_support import SCOPE, build_pipeline

PROFILE = LexicalProfile("a" * 64, "b" * 64, "c" * 64, "d" * 64, 1.2, 0.75, 10, 12.5, 5)


@pytest.mark.unit
def test_roles_scope_history_and_classification_grant() -> None:
    grant = authorize_search(
        roles=("retrieval-reader",),
        data_scopes=(SCOPE,),
        purpose_code="R",
        scope_key=SCOPE,
        pinned=False,
    )
    assert grant.classifications == ("PUBLIC", "INTERNAL")
    sensitive = authorize_search(
        roles=("analyst",),
        data_scopes=(SCOPE, "pii"),
        purpose_code="R",
        scope_key=SCOPE,
        pinned=False,
    )
    assert "RESTRICTED" in sensitive.classifications
    assert effective_classifications(grant, ("RESTRICTED", "INTERNAL")) == ("INTERNAL",)
    for roles, scopes, pinned in (
        (("guest",), (SCOPE,), False),
        (("retrieval-reader",), ("other",), False),
        (("retrieval-reader",), (SCOPE,), True),
    ):
        with pytest.raises(Forbidden):
            authorize_search(
                roles=roles, data_scopes=scopes, purpose_code="R", scope_key=SCOPE, pinned=pinned
            )
    assert authorize_search(
        roles=("vector-auditor",),
        data_scopes=(SCOPE,),
        purpose_code="R",
        scope_key=SCOPE,
        pinned=True,
    ).historical


@pytest.mark.unit
def test_query_validation_is_profile_pinned() -> None:
    with pytest.raises(QueryInvalid):
        validate_dense_query((0.5,) * 1024, 1024)
    with pytest.raises(QueryInvalid):
        validate_dense_query((float("nan"),) + (0.0,) * 1023, 1024)
    validate_dense_query((1.0,) + (0.0,) * 1023, 1024)
    assert validate_lexical_query(((1, 1.0), (4, 0.5)), PROFILE, PROFILE.vocabulary_root) == {
        1: 1.0,
        4: 0.5,
    }
    for weights, root in (
        (((1, 1.0),), "e" * 64),
        (((7, 1.0),), PROFILE.vocabulary_root),
        (((1, 0.0),), PROFILE.vocabulary_root),
    ):
        with pytest.raises(QueryInvalid):
            validate_lexical_query(weights, PROFILE, root)


@pytest.mark.unit
def test_explicit_pin_reads_history_and_filters_are_applied_in_the_store() -> None:
    pipeline = build_pipeline()
    pipeline.materialize("manifest-1", 1)
    pipeline.activate("manifest-1", 1, expected_previous=None, expected_projection=0)
    query = pipeline.dense_query("chính sách hoàn tiền")
    denied = pipeline.search(query, pipeline.pinned("manifest-1", 1))
    assert denied.status == "DENIED" and denied.error.code == "L3-M02-FORBIDDEN"
    audited = pipeline.search(query, pipeline.pinned("manifest-1", 1), roles=("vector-auditor",))
    assert audited.status == "OK" and audited.hits
    filtered = pipeline.search(
        query,
        pipeline.current("manifest-1", 1, 1),
        filters=SearchFilterV1(document_types=("CASE_NOTE",)),
    )
    assert filtered.status == "OK"
    assert filtered.hits and {hit.document_type for hit in filtered.hits} == {"CASE_NOTE"}
    assert filtered.eligible_count == len(filtered.hits)
    none = pipeline.search(
        query, pipeline.current("manifest-1", 1, 1), filters=SearchFilterV1(asset_ids=("nope",))
    )
    assert none.status == "OK" and none.hits == () and none.eligible_count == 0
