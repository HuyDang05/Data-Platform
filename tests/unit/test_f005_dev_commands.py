"""Developer-command coverage for F005 fixtures, demo, and eval."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scripts import dev


@pytest.mark.unit
def test_f005_fixtures_verify_maps_gold_assets() -> None:
    result = dev.inspect_f005_fixtures(action="verify", fixture_set="p1")
    ids = {item["gold_id"] for item in result["assets"]}
    assert {"A", "B", "F", "G", "H"} <= ids
    assert result["fixture_id"] == "f005-classification-p1"


@pytest.mark.unit
def test_f005_demo_runs_the_matching_e2e_scenario(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f005-rule-only-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f005_demo(mode="RULE_ONLY")
    assert result["feature"] == "F005"
    assert result["proposal_only"] is True
    dev.run_verify.assert_called_once_with(scenario="f005-rule-only-e2e", ci=False)


@pytest.mark.unit
def test_f005_demo_cli_requires_mode() -> None:
    with pytest.raises(ValueError, match="f005-demo requires --mode"):
        dev._validate_cli_arguments(dev._parser().parse_args(["f005-demo"]))
