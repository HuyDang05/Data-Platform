"""Developer-command coverage for the pinned F002 acceptance fixture."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from scripts import dev


@pytest.mark.unit
@pytest.mark.parametrize("version", ["v1", "v2"])
def test_pdf_fixture_command_validates_the_pinned_inventory(version: str) -> None:
    result = dev.inspect_pdf_fixture(version)

    assert result["fixture_version"] == f"pdf-{version}"
    assert result["synthetic"] is True
    assert result["verified_objects"] == 13
    assert result["content_extraction"] is False


@pytest.mark.unit
def test_pdf_demo_runs_the_register_to_lifecycle_e2e_scenario(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    verification = MagicMock()
    verification.as_dict.return_value = {"scenario": "f002-e2e", "run_id": "test-run"}
    run_verify = MagicMock(return_value=verification)
    monkeypatch.setattr(dev, "run_verify", run_verify)

    result = dev.run_f002_demo()

    assert result["stages"] == ("register", "access", "discover", "query", "lifecycle")
    assert result["content_extraction"] is False
    run_verify.assert_called_once_with(scenario="f002-e2e", ci=False)


@pytest.mark.unit
def test_pdf_fixture_cli_requires_an_explicit_supported_version() -> None:
    with pytest.raises(ValueError, match="pdf-fixture requires"):
        dev._validate_cli_arguments(dev._parser().parse_args(["pdf-fixture"]))
