from pathlib import Path


def test_cp03_cp04_missing_real_targets_are_not_synthesized() -> None:
    registry = Path("docs/integration/layer4/contract-registry.md").read_text(encoding="utf-8")
    assert "DocumentMention" in registry or "DOCUMENT_MENTION" in registry
    assert "BLOCKED" in registry or "DRAFT" in registry
