"""Run migration, API, worker and the React management app from one local entry point."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend" / "management-web-app"


def commands() -> tuple[tuple[str, ...], ...]:
    npm = shutil.which("npm") or "npm"
    return (
        (sys.executable, "-m", "data_platform.bootstrap", "migrate"),
        (sys.executable, "-m", "data_platform.bootstrap", "api"),
        (sys.executable, "-m", "data_platform.bootstrap", "worker"),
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


def run() -> None:
    migration, api, worker, frontend = commands()
    subprocess.run(migration, cwd=ROOT, check=True, timeout=120)  # noqa: S603
    processes = [
        subprocess.Popen(api, cwd=ROOT),  # noqa: S603
        subprocess.Popen(worker, cwd=ROOT),  # noqa: S603
        subprocess.Popen(frontend, cwd=FRONTEND),  # noqa: S603
    ]
    try:
        _wait_ready("http://127.0.0.1:8000/api/management/v1/dashboard")
        print("Management runtime ready: http://127.0.0.1:5173/dashboard")
        for process in processes:
            process.wait()
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Print the four commands only")
    arguments = parser.parse_args(argv)
    if arguments.dry_run:
        for command in commands():
            print(" ".join(command))
        return 0
    run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
