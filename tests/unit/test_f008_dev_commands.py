"""Developer-command coverage for F008 fixtures and intake demo."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scripts import dev


@pytest.mark.unit
def test_f008_fixtures_verify_maps_gold_p1() -> None:
    result = dev.inspect_f008_fixtures(action="verify", fixture_set="p1")
    assert result["fixture_id"] == "f008-intake-p1"
    assert "valid-sql-ready" in result["p1"]
    assert result["queue_name"] == "layer2.intake.v1"
    assert result["extraction"] is False
    assert result["crm_query"] is False


@pytest.mark.unit
def test_f008_demo_runs_valid_sql_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f008-valid-sql-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f008_demo(fixture="valid-sql-ready")
    assert result["feature"] == "F008"
    assert result["extraction"] is False
    dev.run_verify.assert_called_once_with(scenario="f008-valid-sql-e2e", ci=False)
    assert str(result["report"]).endswith("artifacts/f008/acceptance-report.md")


@pytest.mark.unit
def test_f008_demo_runs_e2e_from_f007(monkeypatch: pytest.MonkeyPatch) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f008-f007-handoff-e2e"}
    monkeypatch.setattr(dev, "run_verify", MagicMock(return_value=verification))
    result = dev.run_f008_demo(flow="e2e-from-f007")
    assert result["fixture"] == "e2e-from-f007"
    dev.run_verify.assert_called_once_with(scenario="f008-f007-handoff-e2e", ci=False)


@pytest.mark.unit
def test_f008_demo_cli_requires_fixture_or_flow() -> None:
    with pytest.raises(ValueError, match="f008-demo requires"):
        dev._validate_cli_arguments(dev._parser().parse_args(["f008-demo"]))
