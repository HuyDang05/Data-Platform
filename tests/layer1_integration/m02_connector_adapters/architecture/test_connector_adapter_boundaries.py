"""Static dependency boundaries for the business-only M02 slice."""

from pathlib import Path

ROOT = Path("src/data_platform/layer1_integration/m02_connector_adapters")


def test_domain_is_framework_and_provider_sdk_free() -> None:
    content = "\n".join(
        path.read_text(encoding="utf-8") for path in (ROOT / "domain").rglob("*.py")
    )
    for forbidden in (
        "pydantic",
        "sqlalchemy",
        "fastapi",
        "boto3",
        "pymongo",
        "psycopg",
        "googleapiclient",
    ):
        assert forbidden not in content


def test_m02_has_no_persistence_routes_workers_or_global_bootstrap() -> None:
    paths = {path.name for path in ROOT.rglob("*.py")}
    assert not paths.intersection(
        {"repository.py", "models.py", "router.py", "worker.py", "migration.py"}
    ) - {"models.py"}
    assert "bootstrap.py" not in paths


def test_catalog_domain_has_no_cross_module_or_framework_dependency() -> None:
    content = (ROOT / "domain" / "catalog.py").read_text(encoding="utf-8")
    assert "source_registry" not in content
    assert "validation_discovery" not in content
    assert "pydantic" not in content
    assert "sqlalchemy" not in content


def test_canonical_catalog_key_set_has_one_backend_owner() -> None:
    owners = []
    for path in Path("src/data_platform").rglob("*.py"):
        if "CATALOG_KEYS =" in path.read_text(encoding="utf-8"):
            owners.append(path.as_posix())
    assert owners == [
        "src/data_platform/layer1_integration/m02_connector_adapters/domain/catalog.py"
    ]


def test_common_management_orchestration_imports_no_provider_sdk_or_adapter() -> None:
    content = Path("src/data_platform/layer1_integration/wiring/management_runtime.py").read_text(
        encoding="utf-8"
    )
    for forbidden in (
        "infrastructure.mongodb",
        "infrastructure.wave_a",
        "pymongo",
        "googleapiclient",
        'worker_id="mongodb-',
        '"mongodb-metadata-v1"',
    ):
        assert forbidden not in content
