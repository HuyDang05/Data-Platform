"""Synthetic application module with an intentionally reversed dependency."""

from data_platform.foundation.infrastructure.db.session import DatabaseRuntime

__architecture_module__ = "data_platform.foundation.application.synthetic"
__all__ = ["DatabaseRuntime"]
