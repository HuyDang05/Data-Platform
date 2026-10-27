"""Side-effect-free M03 queue registration decision."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class DocumentExtractionRegistration:
    enabled: bool
    queue: str = "layer2.m03.document-extraction.v1"


def document_extraction_registration(
    *,
    contract_bridge_passed: bool,
    file_reader_v2_enabled: bool,
    runtime_enabled: bool,
    checkpoint_approved: bool,
) -> DocumentExtractionRegistration:
    return DocumentExtractionRegistration(
        contract_bridge_passed
        and file_reader_v2_enabled
        and runtime_enabled
        and checkpoint_approved
    )


__all__ = ["DocumentExtractionRegistration", "document_extraction_registration"]
