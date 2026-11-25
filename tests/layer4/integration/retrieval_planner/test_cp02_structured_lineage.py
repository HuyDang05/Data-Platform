from pathlib import Path


def test_cp02_real_targets_are_truthfully_recorded_blocked() -> None:
    registry = Path("docs/integration/layer4/contract-registry.md").read_text(encoding="utf-8")
    assert "L4-M02" in registry
    assert "BLOCKED" in registry or "DRAFT" in registry
