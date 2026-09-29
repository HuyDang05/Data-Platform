"""Synthetic Layer 2 postgres adapter importing Layer 1 credential internals."""

from data_platform.layer1.infrastructure.postgres.credentials import LocalCredentialResolver

__architecture_module__ = "data_platform.layer2.infrastructure.postgres.controlled_access"
__all__ = ["LocalCredentialResolver"]
