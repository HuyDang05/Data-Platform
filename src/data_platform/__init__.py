"""Enterprise data platform modular monolith."""

import os

# OpenBLAS (bundled with numpy) commits a per-thread buffer for every logical CPU on import:
# ~480 MB of committed memory per process on a 16-thread machine, almost none of it used.
# Every API/worker/scheduler process imports numpy, and solo workers run one task at a time,
# so multi-threaded BLAS buys nothing while dozens of processes exhaust the commit limit
# (MemoryError in large routes). Set before any submodule can import numpy; an explicit
# environment value still wins.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

__version__ = "0.1.0"
