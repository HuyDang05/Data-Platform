"""Synthetic Layer 1 application module importing Foundation internals."""

from data_platform.foundation.infrastructure.db import session

__architecture_module__ = "data_platform.layer1.application.synthetic"
__all__ = ["session"]
