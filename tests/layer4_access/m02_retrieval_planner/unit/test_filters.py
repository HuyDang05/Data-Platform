from data_platform.layer4_access.m02_retrieval_planner.domain.filters import FilterSet


def test_client_filter_can_only_narrow_and_denied_values_disappear() -> None:
    authorized = FilterSet(source_ids=frozenset({"allowed", "also-allowed"}))
    effective = authorized.intersect(FilterSet(source_ids=frozenset({"allowed", "DENIED-CANARY"})))
    assert effective.source_ids == frozenset({"allowed"})
    assert "DENIED-CANARY" not in repr(effective.safe_mapping())


def test_row_policy_mismatch_is_unsatisfiable() -> None:
    effective = FilterSet(row_policy_checksum="a" * 64).intersect(
        FilterSet(row_policy_checksum="b" * 64)
    )
    assert effective.row_policy_checksum == "UNSATISFIABLE"
