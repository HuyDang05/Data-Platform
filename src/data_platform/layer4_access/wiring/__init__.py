"""Layer 4 runtime wiring: real M02-M08 behind the L4-M01 orchestration ports.

L4-M01 owns the governed lifecycle and talks to its collaborators only through its own ports.
This package is the composition-level glue that implements those ports with the real modules
(M08 policy file, M06 snapshot authority and lineage, M02 planner, M03 structured retrieval,
M07 evidence composition) over the Layer 3 runtime. It owns no data, no storage and no rules of
its own beyond translating between the modules' public contracts.
"""

from .runtime import Layer4Wiring, build_layer4_dependencies

__all__ = ["Layer4Wiring", "build_layer4_dependencies"]
