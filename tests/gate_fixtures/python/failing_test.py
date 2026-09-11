"""Intentional failing test collected only by an explicit gate probe."""

import os


if os.environ.get("RUN_F000_NEGATIVE_GATE") == "1":

    def test_intentional_gate_failure() -> None:
        assert False
