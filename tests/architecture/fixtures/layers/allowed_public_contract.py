"""Synthetic Layer 2 consumer of a versioned Layer 1 public contract."""

from data_platform.layer1.contracts import DataAssetContract  # type: ignore[import-untyped]

__architecture_module__ = "data_platform.layer2.application.synthetic"
__all__ = ["DataAssetContract"]
