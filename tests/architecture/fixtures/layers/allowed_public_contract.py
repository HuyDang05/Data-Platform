"""Synthetic Layer 2 consumer of the Layer 1 public contract package."""

from data_platform.layer1_integration import contracts as layer1_contracts

__architecture_module__ = "data_platform.layer2_processing.application.synthetic"
__all__ = ["layer1_contracts"]
