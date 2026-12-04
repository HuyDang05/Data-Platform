"""Launch the actual composition root against an isolated disposable database."""

# ruff: noqa: S603, E402
# Explicit local child-process argv; configuration contains only test-owned file references.
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import psutil
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

if __name__ == "__main__":
    # Start before importing product code so module-level statements are measured too.
    from tests.support.child_coverage import start_child_coverage

    start_child_coverage()

from data_platform.foundation.infrastructure.configuration.settings import EnvironmentConfiguration
from data_platform.foundation.infrastructure.db.migrations import (
    Layer3CatalogMigrationRunner,
    Layer3VectorMigrationRunner,
    OrderedMigrationRunner,
)
from tests.support.child_coverage import request_flush
from tests.support.services import validate_local_url


class TestRuntime:
    __test__ = False

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        raw = os.getenv("DP_TEST_POSTGRES_URL", "")
        validate_local_url(raw)
        self.admin_url = make_url(raw)
        self.database_name = "dp_test_runtime_" + uuid.uuid4().hex[:12]
        self.url = self.admin_url.set(database=self.database_name)
        self.processes: dict[str, subprocess.Popen] = {}
        self.streams = []
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.headers = {
            "X-Organization-ID": "dp-test-org",
            "X-Principal-ID": "test-operator",
            "X-Roles": "PLATFORM_ADMIN",
            "Idempotency-Key": "test-command",
        }
        self.settings = None

    def initialize(self) -> None:
        admin = create_engine(
            self.admin_url,
            isolation_level="AUTOCOMMIT",
            hide_parameters=True,
            connect_args={"connect_timeout": 5},
        )
        try:
            with admin.connect() as c:
                c.execute(text('CREATE DATABASE "' + self.database_name + '"'))
        finally:
            admin.dispose()
        secret_root = self.root / "generated-secrets"
        secret_root.mkdir()
        (secret_root / "password").write_text(self.admin_url.password or "", encoding="utf-8")
        (secret_root / "token").write_text(uuid.uuid4().hex * 2, encoding="utf-8")
        (secret_root / "cursor").write_text(uuid.uuid4().hex * 2, encoding="utf-8")
        (secret_root / "cursor-l4").write_text(uuid.uuid4().hex * 2, encoding="utf-8")
        self.settings = EnvironmentConfiguration(
            _env_file=None,
            profile="test",
            environment_id="dp-test-runtime",
            tenant_id="dp-test-org",
            bind_host="127.0.0.1",
            api_port=self.port,
            operational_identity={
                "host": self.url.host,
                "port": self.url.port,
                "database": self.database_name,
            },
            operational_user=self.url.username,
            operational_password_file=secret_root / "password",
            secret_root=secret_root,
            dev_token_file=secret_root / "token",
            credential_store_root=secret_root / "vault",
            database_pool_size=8,
            database_max_overflow=8,
            broker_url=os.environ["DP_TEST_REDIS_URL"],
            smoke_deadline_seconds=180,
            broker_visibility_timeout_seconds=30,
            enable_google_drive_runtime=False,
            enable_layer2_runtime=True,
            layer2_content_root=self.root / "content",
            enable_layer3_catalog_runtime=True,
            layer3_catalog_cursor_secret_file=secret_root / "cursor",
            enable_layer3_curated_runtime=True,
            enable_layer3_vector_runtime=True,
            enable_layer4_unified_access_runtime=True,
            layer4_unified_access_cursor_key_file=secret_root / "cursor-l4",
            layer4_audit_journal_file=self.root / "audit.jsonl",
            m07_dense_profile="none",
            layer4_unified_access_organization_id="dp-test-org",
            management_v1_organization_ids=("dp-test-org",),
        )
        self.config = self.root / "runtime-config.json"
        self.config.write_text(self.settings.model_dump_json(), encoding="utf-8")
        engine = create_engine(self.url, hide_parameters=True)
        try:
            self.migration_first = [r.as_dict() for r in OrderedMigrationRunner(engine).upgrade()]
            self.migration_second = [r.as_dict() for r in OrderedMigrationRunner(engine).upgrade()]
            Layer3CatalogMigrationRunner(engine).upgrade()
            Layer3VectorMigrationRunner(engine).upgrade()
        finally:
            engine.dispose()
        self.start("api")
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if self.processes["api"].poll() is not None:
                raise RuntimeError("Test API exited during startup; see runtime/api.log")
            try:
                response = httpx.get(self.base_url + "/health", timeout=2)
                if response.status_code in {200, 503}:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        raise RuntimeError("Test API startup deadline exceeded")

    def start(self, role: str, pool_size: int | None = None) -> None:
        stream = (self.root / (role + ".log")).open("a", encoding="utf-8")
        self.streams.append(stream)
        config_path = self.config
        if pool_size is not None:
            config = json.loads(self.config.read_text(encoding="utf-8"))
            config.update(database_pool_size=pool_size, database_max_overflow=0)
            config_path = self.root / (role + "-config.json")
            config_path.write_text(json.dumps(config), encoding="utf-8")
        env = {
            **os.environ,
            "DP_TEST_RUNTIME_CONFIG": str(config_path),
            "DP_TEST_DRIVE_ROOT": str(self.root / "fixture-documents"),
            "PYTHONUTF8": "1",
            "DATA_PLATFORM_SOURCE_REVISION": subprocess.check_output(
                ["git", "rev-parse", "HEAD"],  # noqa: S607 - fixed read-only version lookup
                cwd=ROOT,
                text=True,
            ).strip(),
            "DATA_PLATFORM_BUILT_AT": "2026-12-01T00:00:00+00:00",
            "DP_TEST_CHILD_COVERAGE": "1",
            "DP_TEST_COVERAGE_FLUSH": str(self.root / (role + ".coverage-flush")),
        }
        self.processes[role] = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), role],
            cwd=ROOT,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
        )

    def log_offset(self, role: str = "worker") -> int:
        path = self.root / (role + ".log")
        return path.stat().st_size if path.exists() else 0

    def task_durations(self, since: int = 0, role: str = "worker") -> list[tuple[str, float]]:
        """(task name, seconds) of every task the Celery worker reported as succeeded.

        The duration is measured by the worker itself around the task body; ``since`` is a
        byte offset from :meth:`log_offset` that scopes the measurement to one cohort.
        """
        import re

        path = self.root / (role + ".log")
        if not path.exists():
            return []
        with path.open("rb") as stream:
            stream.seek(since)
            text = stream.read().decode("utf-8", errors="replace")
        pattern = re.compile(r"Task (\S+)\[[^\]]+\] succeeded in ([0-9.]+)s")
        return [(name, float(seconds)) for name, seconds in pattern.findall(text)]

    def process_tree(self, role: str) -> list[psutil.Process]:
        """The child and its descendants: on Windows a venv ``python.exe`` is a launcher whose
        child runs the interpreter, so suspending only the launcher would not pause the work."""
        owned = psutil.Process(self.processes[role].pid)
        return [owned, *owned.children(recursive=True)]

    def suspend(self, role: str) -> None:
        for process in self.process_tree(role):
            process.suspend()

    def resume(self, role: str) -> None:
        for process in self.process_tree(role):
            process.resume()

    def stop_process(self, role: str, *, flush: bool = True) -> None:
        """Kill a child; ``flush=False`` is an abrupt crash (no coverage save first)."""
        process = self.processes.pop(role, None)
        if process is not None and process.poll() is None:
            if flush and os.getenv("COVERAGE_FILE"):
                request_flush(self.root / (role + ".coverage-flush"))
            owned = psutil.Process(process.pid)
            children = owned.children(recursive=True)
            for child in children:
                child.kill()
            owned.kill()
            psutil.wait_procs([*children, owned], timeout=10)

    def wait_api(self) -> None:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            if self.processes["api"].poll() is not None:
                raise RuntimeError("Test API exited; see its fixture log")
            try:
                if httpx.get(self.base_url + "/health", timeout=3).status_code in {200, 503}:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        raise RuntimeError("Test API did not become ready")

    def restart_api(self) -> None:
        self.stop_process("api")
        self.start("api")
        self.wait_api()

    def enable_graph_fixture(self) -> None:
        from urllib.parse import urlsplit

        from data_platform.bootstrap import _migrate_layer3

        address = urlsplit(os.environ["DP_TEST_NEO4J_URL"])
        validate_local_url(os.environ["DP_TEST_NEO4J_URL"], database=False)
        secret = self.root / "generated-secrets" / "neo4j-password"
        secret.write_text(address.password or "", encoding="utf-8")
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config.update(
            enable_google_drive_runtime=True,
            enable_layer3_graph_runtime=True,
            layer3_graph_uri=f"bolt://127.0.0.1:{address.port}",
            layer3_graph_username=address.username,
            layer3_graph_password_file=str(secret),
            layer3_sync_interval_seconds=5,
            layer3_reconcile_interval_seconds=5,
            layer3_outbox_interval_seconds=1,
        )
        self.settings = EnvironmentConfiguration(_env_file=None, **config)
        assert _migrate_layer3(self.settings) == 0, "Disposable Layer 3 migrations failed"
        self.config.write_text(self.settings.model_dump_json(), encoding="utf-8")

    def authorize_knowledge(self, scopes: list[str]) -> None:
        policy = json.loads(
            (ROOT / "src/config/layer4/access-policy.json").read_text(encoding="utf-8")
        )
        policy["revision"] += 1
        policy["organizations"] = [policy["organizations"][0]]
        organization = policy["organizations"][0]
        organization.update(
            organization_id="dp-test-org",
            policy_id="dp-test-knowledge",
            effective_from="2000-01-01T00:00:00Z",
            effective_until="2099-01-01T00:00:00Z",
        )
        organization["grants"].update(scopes=scopes, historical_access=True)
        path = self.root / "access-policy.json"
        path.write_text(json.dumps(policy, ensure_ascii=False), encoding="utf-8")
        config = json.loads(self.config.read_text(encoding="utf-8"))
        config.update(
            layer4_access_policy_file=str(path),
            layer4_unified_access_roles=["analyst"],
            layer4_unified_access_scopes=scopes,
        )
        self.settings = EnvironmentConfiguration(_env_file=None, **config)
        self.config.write_text(self.settings.model_dump_json(), encoding="utf-8")
        self.restart_api()

    def close(self) -> None:
        for role in list(self.processes):
            self.stop_process(role)
        for stream in self.streams:
            stream.close()
        admin = create_engine(
            self.admin_url,
            isolation_level="AUTOCOMMIT",
            hide_parameters=True,
            connect_args={"connect_timeout": 5},
        )
        try:
            with admin.connect() as c:
                c.execute(text('DROP DATABASE IF EXISTS "' + self.database_name + '" WITH (FORCE)'))
        finally:
            admin.dispose()
        # Generated secrets are not retained as report artifacts.
        for path in (self.root / "generated-secrets").rglob("*"):
            if path.is_file():
                path.unlink()


def child_main() -> None:
    from data_platform.bootstrap import (
        _layer3_queues,
        _worker_arguments,
        build_runtime,
        create_api_process,
    )

    config = json.loads(Path(os.environ["DP_TEST_RUNTIME_CONFIG"]).read_text(encoding="utf-8"))
    settings = EnvironmentConfiguration(_env_file=None, **config)
    # Only network construction is redirected: all queries go to the disposable MongoDB.
    from pymongo import MongoClient

    from data_platform.layer1_integration.m02_connector_adapters.infrastructure import (
        asset_readers,
        mongodb,
    )

    uri = validate_local_url(os.environ["DP_TEST_MONGODB_URL"])

    def local_mongo(*args: object, **kwargs: object) -> MongoClient:
        return MongoClient(uri, serverSelectionTimeoutMS=5000)

    mongodb.MongoClient = local_mongo
    asset_readers.MongoClient = local_mongo
    if settings.enable_google_drive_runtime:
        from data_platform.layer1_integration.m02_connector_adapters.infrastructure.google_drive import (
            GoogleDriveClientFactory,
        )
        from tests.support.fakes.drive import LocalDrive

        drive_root = Path(os.environ["DP_TEST_DRIVE_ROOT"]).resolve()
        assert drive_root.is_relative_to(Path(config["layer2_content_root"]).resolve().parent)
        GoogleDriveClientFactory.__call__ = lambda self, material, source: LocalDrive(drive_root)
        asset_readers.GoogleDriveContentClient.from_material = classmethod(
            lambda cls, material: LocalDrive(drive_root)
        )
    runtime = build_runtime(settings=settings)
    if sys.argv[1] == "api":
        import uvicorn

        uvicorn.run(
            create_api_process(runtime),
            host="127.0.0.1",
            port=settings.api_port,
            log_level="warning",
        )
    elif sys.argv[1] == "worker":
        runtime.celery.worker_main(_worker_arguments(extra_queues=_layer3_queues(runtime)))
    elif sys.argv[1] == "worker-l2":
        # Layer 1/2 queues only: Layer 3 messages stay in the broker (TC-REL-006).
        runtime.celery.worker_main(_worker_arguments())
    else:
        for entry in runtime.celery.conf.beat_schedule.values():
            task = str(entry.get("task", ""))
            if "resolve" in task and "sources" in task:
                entry["schedule"] = 5.0
        runtime.celery.start(
            [
                "beat",
                "--loglevel=WARNING",
                "--schedule=" + str(Path(config["layer2_content_root"]) / "test-beat"),
            ]
        )


if __name__ == "__main__":
    child_main()
