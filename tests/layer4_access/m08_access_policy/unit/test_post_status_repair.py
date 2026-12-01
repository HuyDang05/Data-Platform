from data_platform.layer4_access.m08_access_policy.domain.revalidation import repair_status


def test_status_never_overstates_support() -> None:
    assert (
        repair_status(
            denied=False,
            required_removed=True,
            optional_removed=False,
            eligible_count=1,
            search_complete=True,
        )
        == "INSUFFICIENT"
    )
    assert (
        repair_status(
            denied=False,
            required_removed=False,
            optional_removed=True,
            eligible_count=1,
            search_complete=True,
        )
        == "PARTIAL"
    )
