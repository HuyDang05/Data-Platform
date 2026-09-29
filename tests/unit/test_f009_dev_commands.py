"""Developer-command coverage for F009 fixtures and structured-processing demo."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scripts import dev


@pytest.mark.unit
def test_f009_fixtures_verify_maps_gold_p1() -> None:
    result = dev.inspect_f009_fixtures(action="verify", fixture_set="p1")
    assert result["fixture_id"] == "f009-structured-p1"
    assert "valid-customer-batches" in result["p1"]
    assert "f007-f008-f009-e2e" in result["p1"]
    assert result["queue_name"] == "layer2.structured.v1"
    assert result["migration_head"] == "f009_0002"
    assert result["layer3"] is False
    assert result["polars"] is False


@pytest.mark.unit
def test_f009_demo_runs_valid_customer_batches(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f009-valid-customer-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f009_demo(fixture="valid-customer-batches")
    assert result["feature"] == "F009"
    assert result["layer3"] is False
    dev.run_verify.assert_called_once_with(scenario="f009-valid-customer-e2e", ci=False)
    assert str(result["report"]).endswith("artifacts/f009/acceptance-report.md")


@pytest.mark.unit
def test_f009_demo_runs_e2e_from_f007(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f009-f007-handoff-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f009_demo(flow="e2e-from-f007")
    assert result["fixture"] == "e2e-from-f007"
    dev.run_verify.assert_called_once_with(scenario="f009-f007-handoff-e2e", ci=False)


@pytest.mark.unit
def test_f009_demo_cli_requires_fixture_or_flow() -> None:
    with pytest.raises(ValueError, match="f009-demo requires"):
        dev._validate_cli_arguments(dev._parser().parse_args(["f009-demo"]))
