"""Layer 2 foundation package; business behavior remains module-owned and absent."""

from data_platform.layer2.composition import (
    Layer2CapabilityGate,
    Layer2FoundationComposition,
    build_layer2_foundation_composition,
)

__all__ = [
    "Layer2CapabilityGate",
    "Layer2FoundationComposition",
    "build_layer2_foundation_composition",
]
