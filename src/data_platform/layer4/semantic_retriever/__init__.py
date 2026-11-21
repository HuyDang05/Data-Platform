"""L4-M04 semantic/vector retriever public factory surface."""

from .composition import SemanticRetrieverFacade, build_semantic_retriever
from .public.v1 import SemanticExecutionRequestV1, SemanticRetrievalResultV1

__all__ = [
    "SemanticExecutionRequestV1",
    "SemanticRetrievalResultV1",
    "SemanticRetrieverFacade",
    "build_semantic_retriever",
]
