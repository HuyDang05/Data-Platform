"""L2-M07 public V2: the owner review bridge and the Layer 3 materialization reader.

V1 stays unchanged (protected handles only); V2 adds the exact post-mask/dense/lexical
materialization boundary consumed by L3-M02 and the query-preparation port consumed by L4-M04.
"""

from .chunks import (
    CHUNK_SET_ROOT_PROFILE,
    ChunkMaterializationItemV2,
    ChunkMaterializationPageV2,
    chunk_set_root,
)
from .common import (
    MATERIALIZATION_CONSUMER,
    MATERIALIZATION_PURPOSE,
    MaterializationAuthorizationV2,
    MaterializationReadError,
    MaterializationRequestV2,
)
from .embeddings import (
    DENSE_ROOT_PROFILE,
    LEXICAL_ROOT_PROFILE,
    EmbeddingRowPageV2,
    EmbeddingRowV2,
    EmbeddingSetMaterializationV2,
    MaterializationPayloadV2,
    TermWeightV2,
    dense_collection_root,
    dense_row_checksum,
    lexical_collection_root,
    lexical_vector_checksum,
    verify_dense_values,
)
from .lexical import (
    LexicalProfileMaterializationV2,
    VocabularyTermV2,
    corpus_constants_root,
    lexical_profile_root,
    vocabulary_root,
)
from .query_preparation import (
    QUERY_PREPARATION_CONTRACT,
    PreparedQueryV2,
    PreparedTermWeightV2,
    QueryPreparationError,
    QueryPreparationPortV2,
    QueryPreparationRequestV2,
)
from .reader import (
    AuthorizedMaterializationReaderV2,
    ChunkEmbeddingMaterializationReaderV2,
    MaterializationVerificationReaderV2,
    MaterializationVerificationRequestV2,
    MaterializationVerificationResultV2,
    default_materialization_policy,
)
from .review import AppliedReviewReceiptV2, ApplyChunkReviewRequestV2

__all__ = [
    "CHUNK_SET_ROOT_PROFILE",
    "DENSE_ROOT_PROFILE",
    "LEXICAL_ROOT_PROFILE",
    "MATERIALIZATION_CONSUMER",
    "MATERIALIZATION_PURPOSE",
    "QUERY_PREPARATION_CONTRACT",
    "AppliedReviewReceiptV2",
    "ApplyChunkReviewRequestV2",
    "AuthorizedMaterializationReaderV2",
    "ChunkEmbeddingMaterializationReaderV2",
    "ChunkMaterializationItemV2",
    "ChunkMaterializationPageV2",
    "EmbeddingRowPageV2",
    "EmbeddingRowV2",
    "EmbeddingSetMaterializationV2",
    "LexicalProfileMaterializationV2",
    "MaterializationAuthorizationV2",
    "MaterializationPayloadV2",
    "MaterializationReadError",
    "MaterializationRequestV2",
    "MaterializationVerificationReaderV2",
    "MaterializationVerificationRequestV2",
    "MaterializationVerificationResultV2",
    "PreparedQueryV2",
    "PreparedTermWeightV2",
    "QueryPreparationError",
    "QueryPreparationPortV2",
    "QueryPreparationRequestV2",
    "TermWeightV2",
    "VocabularyTermV2",
    "chunk_set_root",
    "corpus_constants_root",
    "default_materialization_policy",
    "dense_collection_root",
    "dense_row_checksum",
    "lexical_collection_root",
    "lexical_profile_root",
    "lexical_vector_checksum",
    "verify_dense_values",
    "vocabulary_root",
]
