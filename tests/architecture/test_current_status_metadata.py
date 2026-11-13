from pathlib import Path

from data_platform.layer5.management_gateway.layer2_capabilities import (
    MODULE_NAMES,
    project_layer2_capabilities,
)

ROOT = Path(__file__).resolve().parents[2]


def test_all_layer2_modules_have_separate_implementation_and_runtime_status() -> None:
    projection = project_layer2_capabilities()
    statuses = projection["module_statuses"]

    assert set(statuses) == set(MODULE_NAMES)
    assert all(item["implementation_status"] == "IMPLEMENTED" for item in statuses.values())
    assert all("runtime_status" in item for item in statuses.values())
    assert all("production_status" in item for item in statuses.values())


def test_current_entry_points_do_not_repeat_superseded_skeleton_claims() -> None:
    current_files = (
        ROOT / "README.md",
        ROOT / "docs/module-status.md",
        ROOT / "docs/runbooks/management-user-guide.md",
        ROOT / "docs/runbooks/local-development.md",
        ROOT / "docs/runbooks/layer2-wave4-production-like.md",
        ROOT / "docs/architecture/boundaries.md",
        ROOT / "src/data_platform/layer1/README.md",
        ROOT / "src/data_platform/layer2/__init__.py",
    )
    forbidden = (
        "No Layer 2 business runtime",
        "M06-M08 are shown as not implemented",
        "M06-M08 are absent",
        "M06, M07 and M08 are absent",
        "M06-M08 and a real Layer 3 consumer do not exist",
        "business runtime absent",
    )

    for path in current_files:
        contents = path.read_text(encoding="utf-8")
        for stale_claim in forbidden:
            assert stale_claim not in contents, f"{path}: stale claim: {stale_claim}"

