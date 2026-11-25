"""Every platform process pins OpenBLAS to one thread before numpy can be imported.

Without it, OpenBLAS commits a buffer per logical CPU (~480 MB per process on 16 threads) and
the local launcher's solo workers exhausted the Windows commit limit (MemoryError).
"""

import os
import subprocess
import sys


def _child_value(environment: dict[str, str]) -> str:
    return subprocess.run(
        [
            sys.executable,
            "-c",
            "import data_platform, os; print(os.environ['OPENBLAS_NUM_THREADS'])",
        ],
        capture_output=True,
        text=True,
        check=True,
        env=environment,
        timeout=60,
    ).stdout.strip()


def test_importing_the_platform_pins_openblas_to_one_thread() -> None:
    environment = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
    assert _child_value(environment) == "1"


def test_an_explicit_openblas_setting_still_wins() -> None:
    assert _child_value({**os.environ, "OPENBLAS_NUM_THREADS": "4"}) == "4"
