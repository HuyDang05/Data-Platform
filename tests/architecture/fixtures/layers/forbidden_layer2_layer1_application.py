"""Synthetic Layer 2 consumer of an internal Layer 1 use case."""

from data_platform.layer1.application.use_cases import ingest  # type: ignore[import-untyped]

__architecture_module__ = "data_platform.layer2.application.synthetic"
__all__ = ["ingest"]
