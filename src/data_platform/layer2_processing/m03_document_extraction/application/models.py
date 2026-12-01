"""Internal reference-only application values."""

from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from data_platform.layer1_integration.contracts.v2 import FileReadHandleV2
from data_platform.layer2_processing.m03_document_extraction.domain import (
    CompleteDocument,
    DocumentElement,
    ExtractionCheckpoint,
    ExtractionSession,
    ParserUnitInput,
    RawFileReceipt,
)


@dataclass(frozen=True, slots=True)
class CommandResult:
    session: ExtractionSession
    duplicate: bool


@dataclass(frozen=True, slots=True)
class VerifiedFile:
    handle: FileReadHandleV2
    receipt: RawFileReceipt
    raw_reference: str
    content_key: str


@dataclass(frozen=True, slots=True)
class RouteDecision:
    format: Literal["PDF", "DOCX", "TXT"]
    parser_name: str
    parser_version: str
    parser_policy_digest: str


@dataclass(frozen=True, slots=True)
class UnitWork:
    session: ExtractionSession
    checkpoint: ExtractionCheckpoint
    parser_input: ParserUnitInput


@dataclass(frozen=True, slots=True)
class UnitCommit:
    elements: tuple[DocumentElement, ...]
    checkpoint: ExtractionCheckpoint
    duplicate: bool
    next_position: int
    complete: bool
    next_secondary: int = 0


@dataclass(frozen=True, slots=True)
class SealResult:
    document: CompleteDocument
    batch_reference_id: UUID


__all__ = [
    "CommandResult",
    "RouteDecision",
    "SealResult",
    "UnitCommit",
    "UnitWork",
    "VerifiedFile",
]
