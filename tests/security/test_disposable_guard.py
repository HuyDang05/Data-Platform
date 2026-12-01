import pytest
from tests.support.services import clean_environment, validate_local_url


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+psycopg://user:pass@cloud.example/dp_test_db",
        "postgresql+psycopg://user:pass@127.0.0.1:5432/production",
        "mongodb://127.0.0.1:27017/production",
        "redis://cloud.example:6379/0",
        "postgresql://127.0.0.1:5432/dp_test_x%2Fproduction",
    ],
)
def test_shared_or_ambiguous_test_targets_are_rejected(url: str) -> None:
    with pytest.raises(ValueError):
        validate_local_url(url)


def test_inherited_real_service_switches_are_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_PLATFORM_RUN_LIVE_ATLAS", "1")
    monkeypatch.setenv("L2_P1_POSTGRES_TEST_URL", "real-service")
    env = clean_environment()
    assert "DATA_PLATFORM_RUN_LIVE_ATLAS" not in env
    assert "L2_P1_POSTGRES_TEST_URL" not in env
