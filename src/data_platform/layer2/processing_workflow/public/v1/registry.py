"""Executable compatibility registry for the DRAFT M01 v1 protocol."""

from types import MappingProxyType

SUPPORTED_CONTRACT_VERSIONS = MappingProxyType(
    {
        "MANIFEST_INTAKE_RECEIPT": frozenset({"1.0"}),
        "PROCESSING_STEP_COMMAND": frozenset({"1.0"}),
        "PROCESSING_STEP_STATUS": frozenset({"1.0"}),
        "WORKFLOW_CONTROL_COMMAND": frozenset({"1.0"}),
        "PROCESSING_RUN_STATUS": frozenset({"1.0"}),
    }
)
SUPPORTED_L1_EVENT = "layer1.source-manifest.published.v1"
SUPPORTED_L1_EVENT_VERSION = "1.0"
SUPPORTED_MIME_TYPES = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain",
    }
)


def supports(message_type: str, version: str) -> bool:
    return version in SUPPORTED_CONTRACT_VERSIONS.get(message_type, ())


__all__ = [
    "SUPPORTED_CONTRACT_VERSIONS",
    "SUPPORTED_L1_EVENT",
    "SUPPORTED_L1_EVENT_VERSION",
    "SUPPORTED_MIME_TYPES",
    "supports",
]
