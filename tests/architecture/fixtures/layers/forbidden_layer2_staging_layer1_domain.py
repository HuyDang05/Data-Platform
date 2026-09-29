"""Synthetic Layer 2 staging adapter importing Layer 1 domain."""

from data_platform.layer1.domain.source import RegisteredSource

__architecture_module__ = "data_platform.layer2.infrastructure.staging.s3"
__all__ = ["RegisteredSource"]
