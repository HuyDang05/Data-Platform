from data_platform.layer2_processing.m04_cleaning_normalization.domain import (
    SchemaBaseline,
    compare_baseline,
    observe_shapes,
)


def test_drift_candidate_detects_added_removed_changed_and_mixed_without_promotion() -> None:
    previous_fields = observe_shapes(({"/id": "STRING", "/removed": "STRING", "/age": "INT32"},))
    baseline = SchemaBaseline("baseline-1", 1, previous_fields, "a" * 64)
    current = observe_shapes(
        (
            {"/id": "STRING", "/age": "STRING", "/added": "BOOLEAN"},
            {"/id": "INT64", "/age": "STRING", "/added": "BOOLEAN"},
        )
    )

    candidate = compare_baseline(baseline, current, observation_count=2)

    assert candidate.state == "CANDIDATE"
    assert candidate.predecessor_baseline_id == "baseline-1"
    assert {(item.code, item.source_path) for item in candidate.findings} == {
        ("FIELD_ADDED", "/added"),
        ("FIELD_REMOVED", "/removed"),
        ("TYPE_CHANGED", "/age"),
        ("MIXED_SHAPE", "/id"),
    }


def test_drift_replay_is_deterministic() -> None:
    current = observe_shapes(({"/id": "STRING"},))
    assert compare_baseline(None, current, observation_count=1) == compare_baseline(
        None, current, observation_count=1
    )
