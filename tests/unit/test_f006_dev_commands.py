"""Developer-command coverage for F006 fixtures and HITL demo."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scripts import dev


@pytest.mark.unit
def test_f006_fixtures_verify_maps_gold_reviewers() -> None:
    result = dev.inspect_f006_fixtures(action="verify", fixture_set="p1")
    assert result["fixture_id"] == "f006-review-p1"
    assert result["p1"] == ["A", "B", "C", "D", "E", "F", "G"]
    assert result["no_auto_approve"] is True
    assert result["openmetadata"] is False


@pytest.mark.unit
def test_f006_demo_runs_the_matching_e2e_scenario(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f006-edits-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f006_demo(fixture="A")
    assert result["feature"] == "F006"
    assert result["publish_eligible_only"] is True
    dev.run_verify.assert_called_once_with(scenario="f006-edits-e2e", ci=False)


@pytest.mark.unit
def test_f006_demo_cli_requires_fixture() -> None:
    with pytest.raises(ValueError, match="f006-demo requires --fixture"):
        dev._validate_cli_arguments(dev._parser().parse_args(["f006-demo"]))
