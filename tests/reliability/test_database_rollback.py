"""Stop the actual disposable PostgreSQL server during an uncommitted transaction."""

import os
import re
import shutil
import subprocess
import time

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from tests.support.runtime import TestRuntime
from tests.support.services import COMPOSE

pytestmark = [pytest.mark.reliability, pytest.mark.timeout(180)]


def control(action: str, service: str) -> None:
    project = os.getenv("DP_TEST_COMPOSE_PROJECT", "")
    if not re.fullmatch(r"dp-test-[0-9a-f]{12}", project):
        pytest.skip("BLOCKED: chỉ runner sở hữu Docker project disposable mới được tiêm lỗi")
    assert action in {"stop", "start"} and service in {"postgres", "redis", "neo4j"}
    executable = shutil.which("docker")
    if executable is None:
        pytest.skip("BLOCKED: Docker CLI is unavailable")
    subprocess.run(  # noqa: S603 - explicit whitelist + test-owned project
        [
            executable,
            "compose",
            "--env-file",
            str(COMPOSE.with_name("compose.test.env")),
            "-p",
            project,
            "-f",
            str(COMPOSE),
            action,
            service,
        ],
        env=os.environ,
        check=True,
        capture_output=True,
        timeout=60,
    )


@pytest.mark.tc("TC-REL-003")
@pytest.mark.req("NFR-03", "NFR-04")
def test_database_outage_rolls_back_partial_transaction_and_accepts_new_work(
    system_runtime: TestRuntime,
) -> None:
    engine = create_engine(
        system_runtime.url,
        hide_parameters=True,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )
    with engine.begin() as c:
        c.execute(text("CREATE TABLE rel_rollback_probe (id integer PRIMARY KEY)"))
    connection = engine.connect()
    transaction = connection.begin()
    connection.execute(text("INSERT INTO rel_rollback_probe VALUES (1)"))
    try:
        control("stop", "postgres")
    finally:
        control("start", "postgres")
    try:
        transaction.rollback()
    except DBAPIError:
        pass
    finally:
        connection.close()
    deadline = time.monotonic() + 60
    while True:
        try:
            with engine.begin() as c:
                assert c.execute(text("SELECT count(*) FROM rel_rollback_probe")).scalar_one() == 0
                c.execute(text("INSERT INTO rel_rollback_probe VALUES (2)"))
            break
        except DBAPIError:
            if time.monotonic() >= deadline:
                raise
            time.sleep(0.2)
    with engine.connect() as c:
        assert c.execute(text("SELECT id FROM rel_rollback_probe")).scalars().all() == [2]
    engine.dispose()
