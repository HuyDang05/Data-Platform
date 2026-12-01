# ruff: noqa: S603, S607
# Fixed docker compose argv, unique project ID and loopback ports; shell=False.
"""Disposable infrastructure. Never loads .env or development service URLs."""

import os
import secrets
import socket
import subprocess
import uuid
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "tests/infra/compose.test.yml"


def validate_local_url(url: str, *, database: bool = True) -> str:
    p = urlsplit(url)
    if p.hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Only loopback disposable services are allowed")
    if p.scheme not in {
        "postgresql",
        "postgresql+psycopg",
        "redis",
        "mongodb",
        "bolt",
        "neo4j",
        "http",
    }:
        raise ValueError("Unsupported scheme")
    if database and p.scheme.startswith(("postgresql", "mongodb")):
        name = unquote(p.path.strip("/"))
        if not name.startswith("dp_test_") or "/" in name:
            raise ValueError("Database must be named dp_test_*")
    if p.port is None:
        raise ValueError("Explicit test port required")
    return url


def clean_environment() -> dict[str, str]:
    prefixes = ("DATA_PLATFORM_", "L2_", "L3_", "GEMINI_", "GOOGLE_", "MONGODB_", "NEO4J_")
    env = {k: v for k, v in os.environ.items() if not k.startswith(prefixes)}
    env.update(PYTHONUTF8="1", PYTHONHASHSEED=os.getenv("DP_TEST_SEED", "20261201"))
    env["DP_TEST_SEED"] = env["PYTHONHASHSEED"]
    return env


class DisposableStack:
    def __init__(self) -> None:
        self.project = "dp-test-" + uuid.uuid4().hex[:12]
        self.env = clean_environment()
        self.env["DP_TEST_PASSWORD"] = secrets.token_urlsafe(24)
        for service in ("POSTGRES", "REDIS", "MONGODB", "NEO4J"):
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                self.env[f"DP_TEST_{service}_PORT"] = str(sock.getsockname()[1])
        self.started = False
        self.versions = {}

    def command(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        return subprocess.run(
            [
                "docker",
                "compose",
                "--env-file",
                str(COMPOSE.with_name("compose.test.env")),
                "-p",
                self.project,
                "-f",
                str(COMPOSE),
                *args,
            ],
            env=self.env,
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=check,
            timeout=300,
        )

    def start(self) -> dict[str, str]:
        self.started = True
        self.command("up", "-d", "--wait", "--wait-timeout", "180")
        endpoints = {}
        for service, port, scheme, path in [
            ("postgres", "5432", "postgresql+psycopg", "dp_test_platform"),
            ("redis", "6379", "redis", "0"),
            ("mongodb", "27017", "mongodb", "dp_test_source?authSource=admin"),
            ("neo4j", "7687", "bolt", ""),
        ]:
            actual = self.command("port", service, port).stdout.strip().rsplit(":", 1)[1]
            user = "neo4j" if service == "neo4j" else "dp_test"
            auth = "" if service == "redis" else f"{user}:{self.env['DP_TEST_PASSWORD']}@"
            endpoints[service] = validate_local_url(
                f"{scheme}://{auth}127.0.0.1:{actual}/{path}",
                database=service in {"postgres", "mongodb"},
            )
        from sqlalchemy import create_engine, text

        engine = create_engine(endpoints["postgres"], hide_parameters=True)
        try:
            with engine.begin() as connection:
                connection.execute(text("CREATE SCHEMA IF NOT EXISTS layer2_processing"))
        finally:
            engine.dispose()
        self.versions = {
            "project": self.project,
            "images": self.command("images", "--format", "json").stdout,
            "containers": self.command("ps", "--format", "json").stdout,
        }
        versions = {}
        for service, executable in (
            ("postgres", "postgres"),
            ("redis", "redis-server"),
            ("mongodb", "mongod"),
            ("neo4j", "neo4j"),
        ):
            versions[service] = self.command(
                "exec", "-T", service, executable, "--version", check=False
            ).stdout.strip()
        self.versions["service_versions"] = versions
        self.versions["image_digests"] = subprocess.run(
            [
                "docker",
                "image",
                "inspect",
                "pgvector/pgvector:pg17",
                "redis:7",
                "mongo:7",
                "neo4j:5-community",
                "--format",
                "{{json .RepoDigests}}",
            ],
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        ).stdout.strip()
        return endpoints

    def stop(self) -> None:
        if self.started:
            self.command("down", "--volumes", "--remove-orphans")
            self.started = False


def legacy_urls(endpoints: dict[str, str]) -> dict[str, str]:
    pg = validate_local_url(endpoints["postgres"])
    neo = urlsplit(endpoints["neo4j"])
    return dict(
        DP_TEST_POSTGRES_URL=pg,
        DP_TEST_REDIS_URL=endpoints["redis"],
        DP_TEST_MONGODB_URL=endpoints["mongodb"],
        DP_TEST_NEO4J_URL=endpoints["neo4j"],
        DATA_PLATFORM_L3_M02_TEST_DATABASE_URL=pg,
        L2_P1_POSTGRES_TEST_URL=pg,
        L2_M03_POSTGRES_TEST_URL=pg,
        L3_M03_TEST_NEO4J_URI=f"bolt://127.0.0.1:{neo.port}",
        L3_M03_TEST_NEO4J_USERNAME=neo.username or "",
        L3_M03_TEST_NEO4J_PASSWORD=neo.password or "",
    )


def assert_safe_test_environment(environment: dict[str, str], lane: str) -> None:
    for key in (
        "DP_TEST_POSTGRES_URL",
        "DP_TEST_MONGODB_URL",
        "DATA_PLATFORM_L3_M02_TEST_DATABASE_URL",
        "L2_P1_POSTGRES_TEST_URL",
        "L2_M03_POSTGRES_TEST_URL",
    ):
        if environment.get(key):
            validate_local_url(environment[key])
    for key in ("DP_TEST_REDIS_URL", "DP_TEST_NEO4J_URL", "L3_M03_TEST_NEO4J_URI"):
        if environment.get(key):
            validate_local_url(environment[key], database=False)
    if lane != "L3" and any(
        environment.get(key)
        for key in ("DATA_PLATFORM_RUN_LIVE_ATLAS", "L2_M03_LIVE_DRIVE_FIXTURES")
    ):
        raise ValueError(
            "Live-provider test switches are forbidden outside explicitly authorized L3"
        )
