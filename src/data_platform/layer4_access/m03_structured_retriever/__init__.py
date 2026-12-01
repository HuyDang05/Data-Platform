"""DRAFT public and composition surface for L4-M03."""

from .composition import StructuredRetrieverFacade, build_structured_retriever
from .public import v1

__all__ = ["StructuredRetrieverFacade", "build_structured_retriever", "v1"]
