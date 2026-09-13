"""Synthetic Layer 2 consumer of the Layer 1 public contract package."""

from data_platform.layer1 import contracts as layer1_contracts

__architecture_module__ = "data_platform.layer2.application.synthetic"
__all__ = ["layer1_contracts"]
