from pathlib import Path


def test_domain_and_application_have_no_framework_store_or_private_layer3_imports() -> None:
    root = Path("src/data_platform/layer4_access/m02_retrieval_planner")
    checked = [*root.joinpath("domain").glob("*.py"), *root.joinpath("application").glob("*.py")]
    forbidden = (
        "sqlalchemy",
        "django",
        "fastapi",
        "psycopg",
        "repository",
        "data_platform.layer3_storage.",
    )
    for path in checked:
        text = path.read_text(encoding="utf-8").lower()
        assert not any(item in text for item in forbidden), path
