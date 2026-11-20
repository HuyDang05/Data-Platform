"""Public-contract adapters for L3-M03 dependencies."""

from .m04_metadata import M04MetadataAdapter
from .m05_entities import complete_endpoint_index
from .m06_semantics import accepted_references, validate_exact_artifact

__all__ = [
    "M04MetadataAdapter",
    "accepted_references",
    "complete_endpoint_index",
    "validate_exact_artifact",
]
