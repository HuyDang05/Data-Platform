from pathlib import Path

import pytest

ROOT = Path("src/data_platform/layer3_storage/m01_curated_store")


@pytest.mark.architecture
def test_domain_is_framework_free_and_schema_writer_is_unique() -> None:
    domain = "\n".join(path.read_text() for path in (ROOT / "domain").glob("*.py"))
    for forbidden in ("pydantic", "sqlalchemy", "celery"):
        assert forbidden not in domain.lower()
    models = (ROOT / "infrastructure/db/models.py").read_text()
    assert 'LAYER3_CURATED_SCHEMA = "layer3_curated"' in models
    assert "layer2_processing" not in models


@pytest.mark.architecture
def test_application_has_no_adapter_or_cross_schema_imports() -> None:
    application = "\n".join(path.read_text() for path in (ROOT / "application").rglob("*.py"))
    assert "from data_platform.layer3_storage.m01_curated_store.infrastructure" not in application
    assert "layer2_processing" not in application
