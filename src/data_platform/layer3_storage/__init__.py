"""Layer 3 package boundary; no Layer 2 private implementation is re-exported."""

from .wiring.composition import Layer3Composition, build_layer3_composition

__all__ = ["Layer3Composition", "build_layer3_composition"]
