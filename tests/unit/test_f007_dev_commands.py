"""Developer-command coverage for F007 fixtures and catalog-publish demo."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scripts import dev


@pytest.mark.unit
def test_f007_fixtures_verify_maps_gold_p1() -> None:
    result = dev.inspect_f007_fixtures(action="verify", fixture_set="p1")
    assert result["fixture_id"] == "f007-publication-p1"
    assert result["p1"] == ["A", "B", "F", "G"]
    assert result["p3"] == ["C", "D", "E"]
    assert result["catalog_adapter"] == "catalog.fake.v1"
    assert result["layer2_execute"] is False


@pytest.mark.unit
def test_f007_demo_runs_the_matching_e2e_scenario(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f007-sql-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f007_demo(fixture="A")
    assert result["feature"] == "F007"
    assert result["layer2_execute"] is False
    dev.run_verify.assert_called_once_with(scenario="f007-sql-e2e", ci=False)


@pytest.mark.unit
def test_f007_demo_cli_requires_fixture() -> None:
    with pytest.raises(ValueError, match="f007-demo requires --fixture"):
        dev._validate_cli_arguments(dev._parser().parse_args(["f007-demo"]))
