"""Synthetic Layer 2 consumer of an internal Layer 1 repository."""

from data_platform.layer1_integration.infrastructure.repositories import (  # type: ignore[import-untyped]
    DataAssetRepository,
)

__architecture_module__ = "data_platform.layer2_processing.application.synthetic"
__all__ = ["DataAssetRepository"]
