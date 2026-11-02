"""Framework-free domain surface for L2-M02."""

from .batches import BatchReceipt, CollectionRoot, CompletePage, RecordIndex
from .bindings import AdapterBinding, ReferenceAuthorization, SourceBinding, require_same_binding
from .bson_values import BsonValue, array, document
from .checkpoints import Checkpoint, require_resume_binding
from .drift import DriftObservation, detect_drift, shape
from .errors import IngestionError
from .policy import IngestionPolicy
from .sessions import IngestionSession

__all__ = [
    "AdapterBinding",
    "BatchReceipt",
    "BsonValue",
    "Checkpoint",
    "CollectionRoot",
    "CompletePage",
    "DriftObservation",
    "IngestionError",
    "IngestionPolicy",
    "IngestionSession",
    "RecordIndex",
    "ReferenceAuthorization",
    "SourceBinding",
    "array",
    "detect_drift",
    "document",
    "require_resume_binding",
    "require_same_binding",
    "shape",
]
