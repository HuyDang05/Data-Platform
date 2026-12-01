import pytest

from data_platform.layer3_storage.m04_metadata_lineage.domain.jobs import EntryState, JobState
from data_platform.layer3_storage.m04_metadata_lineage.domain.reference_receipts import (
    ReferenceReceipt,
)
from data_platform.layer3_storage.m04_metadata_lineage.domain.routing import (
    CoordinatedJob,
    EntryRecord,
    JobOutcome,
    JobPhase,
    RouteState,
    StreamingRoot,
    entry_state_for,
    evaluate_routes,
    plan_entries,
    retry_delay,
)

H = "a" * 64


def _job(lifecycle: str = "PUBLISHED") -> CoordinatedJob:
    return CoordinatedJob(
        "b" * 64, "org-a", "manifest-1", 1, H, "scope-a", JobState.RUNNING,
        JobPhase.PLANNING, 0, 0, lifecycle, "COMPLETE", H, H,
    )  # fmt: skip


def _entry(group: str, artifact: str, **kwargs: object) -> EntryRecord:
    return EntryRecord(group, artifact, 1, H, True, True, **kwargs)  # type: ignore[arg-type]


def test_m05_m06_fan_out_to_curated_and_graph_and_m07_to_vector() -> None:
    plan = plan_entries(
        _job(),
        (
            _entry("ENTITY_RESOLUTION", "er-1", source_reference_ids=("asset-1",)),
            _entry("SEMANTIC_ARTIFACTS", "sem-1", source_reference_ids=("asset-1",)),
            _entry("CHUNK_SETS", "chunks-1", source_reference_ids=("asset-1",)),
            _entry("NORMALIZED_TEXT", "text-1", source_reference_ids=("asset-1",)),
        ),
    )
    targets = {(route.artifact_id, route.store_module) for route in plan.routes}
    assert targets == {
        ("er-1", "L3-M01"),
        ("er-1", "L3-M03"),
        ("sem-1", "L3-M01"),
        ("chunks-1", "L3-M02"),
        ("text-1", "L3-M01"),
    }
    assert {route.producer_module for route in plan.routes if route.artifact_id == "sem-1"} == {
        "L2-M06"
    }
    assert len({route.route_key for route in plan.routes}) == len(plan.routes)
    assert plan.entry_count == 4 and plan.omitted == ()


def test_unaccepted_entries_and_unpublished_manifests_are_omitted_not_routed() -> None:
    entries = (EntryRecord("NORMALIZED_TEXT", "text-1", 1, H, False, True),)
    assert plan_entries(_job(), entries).omitted == (("NORMALIZED_TEXT", "text-1", 1),)
    superseded = plan_entries(_job("SUPERSEDED"), (_entry("NORMALIZED_TEXT", "text-2"),))
    assert superseded.routes == () and len(superseded.omitted) == 1


def test_declared_producer_must_match_group() -> None:
    with pytest.raises(ValueError, match="PRODUCER_GROUP_MISMATCH"):
        plan_entries(_job(), (_entry("CHUNK_SETS", "chunks-1", producer_module="L2-M06"),))


def test_missing_source_is_an_optional_broken_edge_except_for_collection_groups() -> None:
    plan = plan_entries(
        _job(), (_entry("NORMALIZED_TEXT", "text-1"), _entry("EMBEDDING_SETS", "emb-1"))
    )
    broken = [edge for edge in plan.edges if edge.state == "BROKEN"]
    assert len(broken) == 1
    assert broken[0].required is False
    assert broken[0].missing_reason == "SOURCE_REFERENCE_NOT_PROVIDED"
    assert "text-1" in broken[0].from_id


def test_planning_is_deterministic_for_replay() -> None:
    entries = (_entry("SEMANTIC_ARTIFACTS", "sem-1", evidence_reference_ids=("ev-1", "ev-2")),)
    assert plan_entries(_job(), entries) == plan_entries(_job(), entries)


def test_job_outcome_rules() -> None:
    assert evaluate_routes([RouteState.VERIFIED, RouteState.QUEUED], 0, 5) == JobOutcome.WAITING
    assert evaluate_routes([], 0, 5) == JobOutcome.COMPLETED
    assert (
        evaluate_routes([RouteState.VERIFIED, RouteState.FAILED_INTEGRITY], 0, 5)
        == JobOutcome.FAILED_INTEGRITY
    )
    assert evaluate_routes([RouteState.FAILED_RETRYABLE], 0, 5) == JobOutcome.FAILED_RETRYABLE
    assert evaluate_routes([RouteState.FAILED_RETRYABLE], 4, 5) == JobOutcome.EXHAUSTED
    assert entry_state_for([RouteState.VERIFIED, RouteState.VERIFIED]) == EntryState.INDEXED
    assert entry_state_for([RouteState.VERIFIED, RouteState.DISPATCHED]) == EntryState.PENDING
    assert retry_delay(0).total_seconds() == 60
    assert retry_delay(10).total_seconds() == 3600


def test_streaming_root_requires_sorted_unique_input() -> None:
    root = StreamingRoot("X").extend(["a", "b"])
    assert root.count == 2 and root.hexdigest() == StreamingRoot("X").extend(["a", "b"]).hexdigest()
    with pytest.raises(ValueError, match="ROOT_INPUT_NOT_SORTED_UNIQUE"):
        StreamingRoot("X").extend(["b", "a"])


def test_reference_receipt_is_bound_to_job_and_roots() -> None:
    kwargs = {
        "job_id": "job-1",
        "organization_id": "org-a",
        "manifest_id": "manifest-1",
        "manifest_version": 1,
        "manifest_checksum": H,
        "reference_root": H,
        "reference_count": 3,
        "evidence_root": H,
        "manifest_lineage_root": H,
        "entry_root": H,
        "required_links_complete": True,
    }
    first = ReferenceReceipt.issue(**kwargs)  # type: ignore[arg-type]
    assert first == ReferenceReceipt.issue(**kwargs)  # type: ignore[arg-type]
    changed = ReferenceReceipt.issue(**{**kwargs, "reference_root": "c" * 64})  # type: ignore[arg-type]
    assert changed.receipt_id == first.receipt_id
    assert changed.receipt_checksum != first.receipt_checksum
