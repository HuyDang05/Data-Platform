# ruff: noqa: ANN201
# pytest hookwrapper return value is supplied by pluggy.
"""Session metadata, reviewed trace links and safe lane selection."""

import json
import os
import random
import socket
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from tests.reporting.catalog import infer
from tests.support.runtime import TestRuntime

_ROWS = []


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--dp-lane", choices=["baseline", "L1", "L2", "L3"], default="baseline")
    parser.addoption("--dp-results", default=None)


def pytest_configure(config: pytest.Config) -> None:
    from tests.support.services import assert_safe_test_environment

    try:
        assert_safe_test_environment(dict(os.environ), config.getoption("--dp-lane"))
    except ValueError:
        raise pytest.UsageError(
            "Unsafe test service environment: use the disposable tests/run_all.py runner"
        ) from None
    random.seed(int(os.getenv("DP_TEST_SEED", "20261201")))
    from hypothesis import settings

    settings.register_profile("dp-deterministic", derandomize=True, database=None)
    settings.load_profile("dp-deterministic")
    for marker in (
        "system",
        "reliability",
        "quality",
        "acceptance",
        "static",
        "tc(*ids)",
        "req(*ids)",
    ):
        config.addinivalue_line("markers", marker)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    lane = config.getoption("--dp-lane")
    selected, deselected = [], []
    for item in items:
        path = Path(str(item.path))
        ids, req = infer(path)
        if ids and not list(item.iter_markers("tc")):
            item.add_marker(pytest.mark.tc(*ids))
        if req and not list(item.iter_markers("req")):
            item.add_marker(pytest.mark.req(*req))
        parts = path.parts
        level = next(
            (
                p
                for p in reversed(parts[:-1])
                if p
                in {
                    "unit",
                    "contract",
                    "integration",
                    "security",
                    "architecture",
                    "e2e",
                    "system",
                    "reliability",
                    "performance",
                    "quality",
                    "acceptance",
                    "static",
                }
            ),
            "unit",
        )
        external = level in {"integration", "system", "reliability", "performance"}
        # Real-resource security tests must also be in L2.
        if path.name in {"test_database_roles.py"}:
            external = True
        take = lane == "baseline" or (
            lane == "L1" and not external and level not in {"acceptance", "static"}
        )
        take |= lane == "L2" and external
        take |= lane == "L3" and level == "acceptance"
        if take:
            item.user_properties.extend(
                [
                    ("tc", ";".join(a for m in item.iter_markers("tc") for a in m.args)),
                    ("req", ";".join(a for m in item.iter_markers("req") for a in m.args)),
                    ("level", level),
                    ("lane", lane),
                ]
            )
            selected.append(item)
        else:
            deselected.append(item)
    items[:] = selected
    if deselected:
        config.hook.pytest_deselected(items=deselected)


@pytest.fixture(autouse=True)
def offline_l1(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    if request.config.getoption("--dp-lane") != "L1":
        return
    original = socket.socket.connect

    def local_only(sock: socket.socket, address: object) -> None:
        if isinstance(address, tuple) and not (
            sys._getframe(1).f_code.co_name == "_fallback_socketpair"
            and sys._getframe(1).f_code.co_filename == socket.__file__
        ):
            raise AssertionError("L1 must not open a network connection")
        return original(sock, address)

    monkeypatch.setattr(socket.socket, "connect", local_only)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    report = outcome.get_result()
    if (
        report.when == "call"
        or (report.when == "setup" and report.outcome != "passed")
        or (report.when == "teardown" and report.outcome == "failed")
    ):
        message = str(report.longrepr) if report.longrepr else ""
        if report.passed:
            status = "PASS"
        elif report.failed:
            status = "FAIL"
        elif hasattr(report, "wasxfail"):
            status = "XFAIL"
        else:
            status = (
                "BLOCKED"
                if any(
                    x in message.upper()
                    for x in ("BLOCKED", "PENDING", "REQUIRES", "REQUIRE ", "MISSING")
                )
                else "SKIPPED"
            )
        _ROWS.append(
            dict(
                nodeid=item.nodeid,
                tc=[a for m in item.iter_markers("tc") for a in m.args],
                requirements=[a for m in item.iter_markers("req") for a in m.args],
                lane=item.config.getoption("--dp-lane"),
                level=dict(item.user_properties).get("level", "unit"),
                status=status,
                duration=report.duration,
                message=message,
            )
        )

        target = item.config.getoption("--dp-results")
        if target:
            path = Path(target)
            worker = os.getenv("PYTEST_XDIST_WORKER")
            if worker:
                path = path.with_name(path.stem + "-" + worker + path.suffix)
            path = path.with_suffix(".jsonl")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as evidence:
                evidence.write(json.dumps(_ROWS[-1], ensure_ascii=False) + "\n")


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    target = session.config.getoption("--dp-results")
    if target:
        path = Path(target)
        # xdist workers write separate evidence, avoiding shared-file races.
        worker = os.getenv("PYTEST_XDIST_WORKER")
        if worker:
            path = path.with_name(path.stem + "-" + worker + path.suffix)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(_ROWS, ensure_ascii=False, indent=2), encoding="utf-8")


@pytest.fixture(scope="session")
def system_runtime(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestRuntime]:
    import os

    if not os.getenv("DP_TEST_POSTGRES_URL"):
        pytest.skip("BLOCKED: cần hạ tầng disposable do tests/run_all.py --lanes L2 tạo")
    runtime = TestRuntime(tmp_path_factory.mktemp("system-runtime"))
    try:
        runtime.initialize()
        yield runtime
    finally:
        runtime.close()
