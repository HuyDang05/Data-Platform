"""L3-M02 Vector Index: owns ``layer3_vector``; public surface is ``public.v1`` + composition.

It materializes only L2-M07 CHUNK_SETS/EMBEDDING_SETS routed by L3-M04, never selects a head,
never recomputes BM25 and never fuses A/B results (Layer 4 owns RRF).
"""

from .composition import VectorIndexComposition, compose_vector_index

__all__ = ["VectorIndexComposition", "compose_vector_index"]
