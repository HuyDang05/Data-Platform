"""Measure coverage inside the API, worker and beat processes started by ``TestRuntime``.

The parent pytest process only measures code it runs itself; system, reliability and performance
tests exercise most wiring through child processes. When ``COVERAGE_FILE`` is set (the runner sets
it per lane) a child starts coverage with the project configuration, writes a suffixed data file
next to the lane's ``.coverage`` and saves it periodically, because the fixture ends children with
``kill()`` (no ``atexit``). Before killing, the fixture touches the flush file and waits for the
acknowledgement so the final seconds are not lost.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

SAVE_INTERVAL_SECONDS = 2.0


def start_child_coverage() -> None:
    data_file = os.getenv("COVERAGE_FILE")
    if not data_file or os.getenv("DP_TEST_CHILD_COVERAGE") != "1":
        return
    import coverage

    root = Path(__file__).resolve().parents[2]
    measurement = coverage.Coverage(
        data_file=data_file, data_suffix=True, config_file=str(root / "pyproject.toml")
    )
    measurement.start()
    flush = os.getenv("DP_TEST_COVERAGE_FLUSH")
    lock = threading.Lock()

    def save() -> None:
        with lock:
            for _ in range(3):
                try:
                    measurement.save()
                    return
                except RuntimeError:  # tracer tables changed while copying; retry
                    time.sleep(0.05)

    def loop() -> None:
        while True:
            time.sleep(SAVE_INTERVAL_SECONDS)
            save()
            if flush and Path(flush).exists():
                Path(flush).unlink(missing_ok=True)
                Path(flush + ".done").write_text("saved", encoding="utf-8")

    threading.Thread(target=loop, name="dp-test-coverage", daemon=True).start()


def request_flush(flush: Path, timeout: float = 6.0) -> None:
    """Ask a measured child to save now; returns after its acknowledgement or the timeout."""
    done = Path(str(flush) + ".done")
    done.unlink(missing_ok=True)
    flush.write_text("flush", encoding="utf-8")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not done.exists():
        time.sleep(0.1)
