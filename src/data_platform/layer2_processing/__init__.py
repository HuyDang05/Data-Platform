"""Layer 2 boundary; executable business behavior is owned by modules M01 through M08."""

from data_platform.layer2_processing.wiring.composition import (
    Layer2CapabilityGate,
    Layer2FoundationComposition,
    build_layer2_foundation_composition,
)

__all__ = [
    "Layer2CapabilityGate",
    "Layer2FoundationComposition",
    "build_layer2_foundation_composition",
]
