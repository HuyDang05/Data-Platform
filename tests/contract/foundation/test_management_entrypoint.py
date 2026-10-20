import subprocess
import sys


def test_management_entrypoint_exposes_migration_api_worker_and_frontend() -> None:
    completed = subprocess.run(
        [sys.executable, "scripts/dev_management.py", "--dry-run"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
    )
    output = completed.stdout
    assert "data_platform.bootstrap migrate" in output
    assert "data_platform.bootstrap api" in output
    assert "data_platform.bootstrap worker" in output
    assert "npm" in output and "run dev" in output
