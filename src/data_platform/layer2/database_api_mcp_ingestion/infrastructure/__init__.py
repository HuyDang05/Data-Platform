"""Infrastructure entrypoints for module-local M02 composition."""

from .bson_codec import decode_document, encode_document, encode_value
from .content import LocalRawContentStore, build_local_content_store
from .db import InMemoryIngestionStore, InMemoryUnitOfWorkFactory
from .layer1_reader import Layer1StructuredReaderAdapter
from .policy_catalog import StaticIngestionPolicyCatalog

__all__ = [
    "InMemoryIngestionStore",
    "InMemoryUnitOfWorkFactory",
    "Layer1StructuredReaderAdapter",
    "LocalRawContentStore",
    "StaticIngestionPolicyCatalog",
    "build_local_content_store",
    "decode_document",
    "encode_document",
    "encode_value",
]
