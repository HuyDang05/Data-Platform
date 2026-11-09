"""Run migration, API, worker and the React management app from one local entry point."""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "management-web-app"
MANAGEMENT_PORTS = (8000, 5173)
MIGRATION_TIMEOUT_SECONDS = 120


def commands() -> tuple[tuple[str, ...], ...]:
    npm = shutil.which("npm") or "npm"
    return (
        (sys.executable, "-m", "data_platform.bootstrap", "migrate"),
        (sys.executable, "-m", "data_platform.bootstrap", "api"),
        (sys.executable, "-m", "data_platform.bootstrap", "worker"),
        (sys.executable, "-m", "data_platform.bootstrap", "scheduler"),
        (npm, "run", "dev"),
    )


def _wait_ready(url: str, attempts: int = 40) -> None:
    for _ in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=1) as response:  # noqa: S310 - local URL
                if response.status < 500:
                    return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.25)
    raise RuntimeError(f"management API did not become ready: {url}")


def _port_is_listening(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


def _require_free_management_ports() -> None:
    occupied = [port for port in MANAGEMENT_PORTS if _port_is_listening("127.0.0.1", port)]
    if occupied:
        rendered = ", ".join(str(port) for port in occupied)
        raise RuntimeError(
            f"Management ports {rendered} are already in use by a previous runtime. "
            "Stop the existing dev_management process with Ctrl+C, then start it again."
        )


def _run_migration(command: tuple[str, ...], environment: dict[str, str]) -> None:
    """Run migrations with visible progress and a bounded startup wait."""
    print("[startup 1/3] Applying database migrations...", flush=True)
    started = time.monotonic()
    subprocess.run(  # noqa: S603
        command,
        cwd=ROOT,
        check=True,
        timeout=MIGRATION_TIMEOUT_SECONDS,
        env=environment,
    )
    elapsed = time.monotonic() - started
    print(f"[startup 1/3] Migrations ready ({elapsed:.1f}s).", flush=True)


def _terminate_process_tree(process: subprocess.Popen[bytes], *, platform: str = os.name) -> None:
    if process.poll() is not None:
        return
    if platform == "nt":
        taskkill = shutil.which("taskkill")
        if taskkill is not None:
            subprocess.run(  # noqa: S603 - resolved Windows binary and numeric child PID
                (taskkill, "/PID", str(process.pid), "/T", "/F"),
                check=False,
                capture_output=True,
                timeout=10,
            )
            return
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def run() -> None:
    _require_free_management_ports()
    migration, api, worker, scheduler, frontend = commands()
    environment = os.environ.copy()
    git = shutil.which("git")
    revision = ""
    if git is not None:
        revision = subprocess.run(  # noqa: S603 - resolved git executable, fixed arguments
            (git, "rev-parse", "HEAD"),
            cwd=ROOT,
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        ).stdout.strip()
    if len(revision) != 40 or any(character not in "0123456789abcdef" for character in revision):
        revision = "0" * 40
    environment.setdefault("DATA_PLATFORM_SOURCE_REVISION", revision)
    environment.setdefault("DATA_PLATFORM_BUILT_AT", datetime.now(UTC).isoformat())
    environment.setdefault("DATA_PLATFORM_ENABLE_LAYER2_RUNTIME", "true")
    environment.setdefault("DATA_PLATFORM_LAYER2_CONTENT_ROOT", str(ROOT / ".runtime" / "layer2"))
    _run_migration(migration, environment)
    print("[startup 2/3] Starting API, worker, scheduler, and frontend...", flush=True)
    processes = [
        subprocess.Popen(api, cwd=ROOT, env=environment),  # noqa: S603
        subprocess.Popen(worker, cwd=ROOT, env=environment),  # noqa: S603
        subprocess.Popen(scheduler, cwd=ROOT, env=environment),  # noqa: S603
        subprocess.Popen(frontend, cwd=FRONTEND, env=environment),  # noqa: S603
    ]
    try:
        print("[startup 3/3] Waiting for the management API...", flush=True)
        _wait_ready("http://127.0.0.1:8000/api/management/v1/connectors")
        print("Management runtime ready: http://127.0.0.1:5173/layer2")
        for process in processes:
            process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            _terminate_process_tree(process)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print the five commands only")
    arguments = parser.parse_args(argv)
    if arguments.dry_run:
        for command in commands():
            print(" ".join(command))
        return 0
    try:
        run()
    except KeyboardInterrupt:
        print("Startup cancelled by user; child processes have been stopped.", file=sys.stderr)
        return 130
    except subprocess.TimeoutExpired as error:
        print(
            f"ERROR: Startup phase timed out after {error.timeout} seconds: {error.cmd}",
            file=sys.stderr,
        )
        return 2
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
