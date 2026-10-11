"""Machine verification for reviewed L1-M01 schemas and examples."""

from scripts.verify_contracts import verify_contracts


def test_reviewed_contract_candidates_compile() -> None:
    report = verify_contracts()
    assert report.status == "passed"
    assert "layer1.m01.source-registration.v1" in report.registry_entries
    assert "layer1.m01.source-config-version.v1" in report.registry_entries
