from pathlib import Path

ROOT = Path("src/data_platform/layer4_access/m07_context_evidence_composer")


def test_domain_has_no_framework_store_network_or_fusion_imports() -> None:
    text = "\n".join(path.read_text() for path in (ROOT / "domain").glob("*.py"))
    forbidden = ("pydantic", "sqlalchemy", "psycopg", "neo4j", "pymongo", "httpx", "requests")
    assert not any(token in text for token in forbidden)


def test_module_has_no_persistence_migration_api_or_worker_surface() -> None:
    paths = {path.name for path in ROOT.rglob("*")}
    # "infrastructure" holds only the in-process producer adapters of this module
    assert not {"db", "migrations", "api", "workers", "repository.py"} & paths
