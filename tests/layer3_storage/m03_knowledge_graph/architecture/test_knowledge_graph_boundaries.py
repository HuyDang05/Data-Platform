from pathlib import Path

import pytest
from scripts.check_architecture import check_file


@pytest.mark.architecture
def test_knowledge_graph_sources_preserve_dependency_boundaries() -> None:
    root = Path("src/data_platform/layer3_storage/m03_knowledge_graph")
    violations = [
        violation
        for path in root.rglob("*.py")
        for violation in check_file(path)
        if violation.rule.startswith(("ARCH018", "ARCH019", "ARCH020", "ARCH021"))
    ]
    assert violations == []
