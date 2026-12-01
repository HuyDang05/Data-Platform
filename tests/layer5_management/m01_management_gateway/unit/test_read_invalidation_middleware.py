from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from data_platform.bootstrap import _invalidate_reads_after_commands, _management_organizations


def test_commands_drop_shared_reads_but_reads_and_read_only_posts_do_not() -> None:
    calls: list[int] = []
    app = FastAPI()
    runtime = SimpleNamespace(
        layer2_management=SimpleNamespace(invalidate_reads=lambda: calls.append(1))
    )
    _invalidate_reads_after_commands(app, runtime)  # type: ignore[arg-type]

    @app.get("/api/management/v1/layer2/overview")
    def read() -> dict[str, str]:
        return {}

    @app.post("/api/management/v1/layer2/runs/x/control")
    def command() -> dict[str, str]:
        return {}

    @app.post("/api/management/v1/knowledge/query")
    def query() -> dict[str, str]:
        return {}

    client = TestClient(app)
    client.get("/api/management/v1/layer2/overview")
    client.post("/api/management/v1/knowledge/query")
    assert calls == []
    client.post("/api/management/v1/layer2/runs/x/control")
    assert calls == [1]


def test_prewarm_organizations_are_the_sync_orgs_and_the_tenant_once() -> None:
    settings = SimpleNamespace(
        layer3_sync_organization_ids=("thesis-org", "tenant"), tenant_id="tenant"
    )
    assert _management_organizations(settings) == ("thesis-org", "tenant")  # type: ignore[arg-type]
