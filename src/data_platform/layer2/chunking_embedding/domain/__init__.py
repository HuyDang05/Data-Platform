"""Framework-free domain package for L2-M07."""

from .canonicalization import artifact_id, cache_key, chunk_key, collection_root, domain_hash
from .chunks import Chunk, ChunkLink, ContentState, EmbeddingState, LinkKind
from .errors import M07DomainError, M07ErrorCode
from .policies import ChunkPolicy, EmbeddingProfile, ExecutionKind
from .sessions import Checkpoint, ChunkSession, ChunkSet, SessionState, SetState
from .vectors import CanonicalVector, canonicalize_vector

__all__ = [
    "CanonicalVector",
    "Checkpoint",
    "Chunk",
    "ChunkLink",
    "ChunkPolicy",
    "ChunkSession",
    "ChunkSet",
    "ContentState",
    "EmbeddingProfile",
    "EmbeddingState",
    "ExecutionKind",
    "LinkKind",
    "M07DomainError",
    "M07ErrorCode",
    "SessionState",
    "SetState",
    "artifact_id",
    "cache_key",
    "canonicalize_vector",
    "chunk_key",
    "collection_root",
    "domain_hash",
]
