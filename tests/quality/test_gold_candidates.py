# ruff: noqa: S311
# Seeded generator reproduces the sampler; not used for secrets.
"""The DS-03 sampler is reproducible, stratified and never leaks an entity across partitions."""

import random

import httpx
import pytest
from tests.quality.gold_candidates import SEED, partition_of, sample_ds03

pytestmark = [pytest.mark.quality, pytest.mark.req("FR-07")]


def fake_explorer() -> httpx.Client:
    entities = {
        f"e{i}": {
            "entity_id": f"e{i}",
            "entity_type": "CUSTOMER" if i < 30 else "ORDER",
            "members": [
                {"member_id": f"e{i}-m{j}", "source_display_name": f"S{j}", "values": {"k": i}}
                for j in range(2)
            ],
            "near_misses": [{"other": f"e{(i + 1) % 60}", "score_bp": 7000}],
        }
        for i in range(60)
    }

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.removeprefix("/api/management/v1")
        if path == "/layer2/entity-resolution/explorer/entities":
            cards = [
                {k: v for k, v in e.items() if k in {"entity_id", "entity_type"}}
                for e in entities.values()
            ]
            return httpx.Response(200, json={"items": cards, "next_offset": None})
        return httpx.Response(200, json=entities[path.rsplit("/", 1)[1]])

    return httpx.Client(
        base_url="http://stack/api/management/v1", transport=httpx.MockTransport(handler)
    )


def test_sampler_is_stratified_reproducible_and_partition_safe() -> None:
    first = sample_ds03(fake_explorer(), 40, random.Random(SEED))
    again = sample_ds03(fake_explorer(), 40, random.Random(SEED))
    assert first == again and first
    assert {row["stratum"] for row in first} == {"LINKED", "NEAR_MISS", "RANDOM"}
    assert {row["entity_type"] for row in first} == {"CUSTOMER", "ORDER"}
    pairs = [tuple(sorted((row["left_id"], row["right_id"]))) for row in first]
    assert len(pairs) == len(set(pairs))
    for row in first:
        entities = {row["left_id"].split("-")[0], row["right_id"].split("-")[0]}
        assert {partition_of(e) for e in entities} == {row["partition"]}
    assert all(row.get("match") in (None, "") for row in first)  # never pre-labelled
