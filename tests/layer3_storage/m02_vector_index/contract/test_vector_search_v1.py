"""VectorSearchPortV1: independent modes, one visibility selector, filters, citation, no hybrid."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer3_storage.m02_vector_index.public.v1 import (
    VectorSearchRequestV1,
    VectorSearchResponseV1,
)

EXAMPLES = json.loads(
    Path("specs/l3-m02-vector-index/contracts/examples/vector-search-v1.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.contract
def test_modes_are_dense_or_lexical_only_and_never_hybrid() -> None:
    dense = EXAMPLES["dense"]
    assert VectorSearchRequestV1.model_validate(dense).query.mode == "DENSE"
    assert VectorSearchRequestV1.model_validate(EXAMPLES["lexical_pinned"]).query.mode == "LEXICAL"
    with pytest.raises(ValidationError):
        VectorSearchRequestV1.model_validate(
            {**dense, "query": {**dense["query"], "mode": "HYBRID"}}
        )
    with pytest.raises(ValidationError):
        VectorSearchResponseV1.model_validate({**EXAMPLES["ok"], "mode": "HYBRID"})
    assert "rrf_score" not in VectorSearchResponseV1.model_fields


@pytest.mark.contract
def test_exactly_one_visibility_selector_and_pinned_reason() -> None:
    dense = EXAMPLES["dense"]
    pinned = EXAMPLES["lexical_pinned"]["visibility"]
    with pytest.raises(ValidationError):
        VectorSearchRequestV1.model_validate(
            {**dense, "visibility": {**dense["visibility"], **pinned}}
        )
    with pytest.raises(ValidationError):
        VectorSearchRequestV1.model_validate(
            {
                **dense,
                "visibility": {
                    key: value for key, value in pinned.items() if key != "historical_access_reason"
                },
            }
        )


@pytest.mark.contract
def test_query_profile_filter_and_limit_bounds() -> None:
    dense = EXAMPLES["dense"]
    lexical = EXAMPLES["lexical_pinned"]
    for bad in (
        {**dense, "limit": 51},
        {**dense, "profile_root": "not-a-root"},
        {**dense, "query": {**dense["query"], "values": dense["query"]["values"][:-1]}},
        {**dense, "filter": {"classifications": ["SECRET"]}},
        {**dense, "filter": {"asset_ids": ["a", "a"]}},
        {**lexical, "query": {**lexical["query"], "weights": []}},
        {**lexical, "query": {**lexical["query"], "text": "raw query text"}},
        {
            **lexical,
            "query": {
                **lexical["query"],
                "weights": [{"term_id": 1, "weight": 1.0}, {"term_id": 1, "weight": 2.0}],
            },
        },
    ):
        with pytest.raises(ValidationError):
            VectorSearchRequestV1.model_validate(bad)


@pytest.mark.contract
def test_hits_carry_identity_score_citation_and_no_payload() -> None:
    response = VectorSearchResponseV1.model_validate(EXAMPLES["ok"])
    hit = response.hits[0]
    assert hit.citation.evidence_reference_ids and hit.artifact_checksum and hit.profile_root
    assert not {"text", "text_masked", "values", "embedding", "payload_ref"} & set(
        type(hit).model_fields
    )
    with pytest.raises(ValidationError):
        VectorSearchResponseV1.model_validate(
            {**EXAMPLES["denied"], "hits": EXAMPLES["ok"]["hits"]}
        )
    with pytest.raises(ValidationError):
        VectorSearchResponseV1.model_validate(
            {**EXAMPLES["ok"], "hits": [{**EXAMPLES["ok"]["hits"][0], "rank": 2}]}
        )
