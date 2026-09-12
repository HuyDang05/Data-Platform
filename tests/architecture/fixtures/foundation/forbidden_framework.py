"""Synthetic application module with an intentionally leaked framework import."""

from sqlalchemy import Engine

__architecture_module__ = "data_platform.foundation.application.synthetic"
__all__ = ["Engine"]
