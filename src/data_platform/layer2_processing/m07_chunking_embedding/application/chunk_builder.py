"""Deterministic structure-aware chunk drafting for one document.

ordered source elements -> masked atomic units (oversize elements split at
safe boundaries) -> bounded packing (header tokens reserved) -> same-document
overlap -> rendered text with a code-point citation map back to source lines.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from ..domain.chunks import is_low_value
from ..domain.overlap import fit_overlap, select_overlap_suffix
from ..domain.packing import pack_units
from ..domain.policies import ChunkPolicy
from ..domain.spans import SourceSpan, SpanRole
from ..domain.splitting import split_text
from ..domain.units import AtomicUnit, UnitKind

_UNIT_KIND = {
    "HEADING": UnitKind.HEADING,
    "PARAGRAPH": UnitKind.PARAGRAPH,
    "LIST_ITEM": UnitKind.LIST_ITEM,
    "TABLE_ROW": UnitKind.TABLE_ROW,
    "CODE_BLOCK": UnitKind.CODE,
    "JSON_BLOCK": UnitKind.JSON,
    "DOCUMENT_ROOT": UnitKind.PARAGRAPH,
    "RECORD_FIELD": UnitKind.PARAGRAPH,
}


@dataclass(frozen=True, slots=True)
class SourceElement:
    element_id: str
    ordered_index: int
    role: str
    section_path: tuple[str, ...]
    text: str
    evidence_ref: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Piece:
    """A rendered fragment of one source line (source text or a mask token)."""

    render_start: int
    render_end: int
    kind: str  # SOURCE | MASK_TOKEN
    source_start: int
    source_end: int


@dataclass(frozen=True, slots=True)
class RenderedLine:
    element_id: str
    ordered_index: int
    span_role: str  # PRIMARY | OVERLAP | DEPENDENCY_CONTEXT
    source_start: int
    source_end: int
    text: str
    render_start: int
    render_end: int
    pieces: tuple[Piece, ...]
    evidence_ref: dict[str, Any]
    source_checksum: str


@dataclass(frozen=True, slots=True)
class ChunkDraft:
    ordinal: int
    text: str
    header_text: str
    header_length: int
    lines: tuple[RenderedLine, ...]
    token_count: int
    primary_tokens: int
    context_tokens: int
    section_path: tuple[str, ...]
    under_min_reason: str | None
    oversized: bool
    incomplete_context: bool
    masked_count: int


@dataclass(frozen=True, slots=True)
class Exclusion:
    element_id: str
    ordered_index: int
    reason: str
    character_count: int
    token_count: int
    evidence_ref: dict[str, Any]


class Masker:
    def __init__(self, config: Mapping[str, Any]) -> None:
        self.token = str(config.get("token", "[MASK]"))
        self._patterns = tuple(
            re.compile(str(item["pattern"]), re.UNICODE) for item in config.get("patterns", ())
        )

    def ranges(self, text: str) -> list[tuple[int, int]]:
        found: list[tuple[int, int]] = []
        for pattern in self._patterns:
            found.extend(
                match.span() for match in pattern.finditer(text) if match.end() > match.start()
            )
        found.sort()
        merged: list[tuple[int, int]] = []
        for start, end in found:
            if merged and start < merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        return merged

    def apply(self, text: str) -> tuple[str, list[tuple[int, int, str]]]:
        """Masked text plus ``(source_start, source_end, kind)`` pieces in order."""
        pieces: list[tuple[int, int, str]] = []
        rendered: list[str] = []
        cursor = 0
        for start, end in self.ranges(text):
            if start > cursor:
                pieces.append((cursor, start, "SOURCE"))
                rendered.append(text[cursor:start])
            pieces.append((start, end, "MASK_TOKEN"))
            rendered.append(self.token)
            cursor = end
        if cursor < len(text):
            pieces.append((cursor, len(text), "SOURCE"))
            rendered.append(text[cursor:])
        return "".join(rendered), pieces


@dataclass(frozen=True, slots=True)
class _UnitSource:
    element: SourceElement
    start: int
    end: int

    @property
    def original(self) -> str:
        return self.element.text[self.start : self.end]


def effective_policy(
    config: Mapping[str, Any], *, policy_root: str, header_tokens: int
) -> ChunkPolicy:
    """Chunk limits with the context header reserved inside the hard maximum."""
    hard = int(config["hard_max_tokens"]) - header_tokens
    target = max(1, int(config["target_tokens"]) - header_tokens)
    minimum = max(1, min(int(config["min_tokens"]), target))
    if hard < target or hard < 50:
        raise ValueError("TOKEN_BUDGET_CONFLICT")
    return ChunkPolicy(
        policy_root=policy_root,
        min_tokens=minimum,
        target_tokens=target,
        hard_max_tokens=hard,
        overlap_tokens=min(64, int(config.get("overlap_tokens", 0))),
        max_repack_passes=2,
    )


def build_chunks(
    elements: Sequence[SourceElement],
    *,
    header_text: str,
    config: Mapping[str, Any],
    policy_root: str,
    tokenizer: Any,
    masker: Masker,
    separator: str = "\n",
) -> tuple[list[ChunkDraft], list[Exclusion]]:
    header_tokens = tokenizer.count(header_text) if header_text else 0
    policy = effective_policy(config, policy_root=policy_root, header_tokens=header_tokens)
    units: list[AtomicUnit] = []
    sources: dict[str, _UnitSource] = {}
    exclusions: list[Exclusion] = []
    for element in sorted(elements, key=lambda item: item.ordered_index):
        text = element.text
        tokens = tokenizer.count(text)
        reason = is_low_value(text, token_count=tokens)
        if reason is not None:
            exclusions.append(
                Exclusion(
                    element.element_id,
                    element.ordered_index,
                    reason,
                    len(text),
                    tokens,
                    element.evidence_ref,
                )
            )
            continue
        offsets = tuple(tokenizer.tokenize(text).codepoint_offsets)
        parts = (
            [(0, len(text))]
            if tokens <= policy.hard_max_tokens
            else [
                (part.start_cp, part.end_cp_exclusive)
                for part in split_text(text, max_tokens=policy.target_tokens, token_offsets=offsets)
            ]
        )
        for start, end in parts:
            original = text[start:end]
            if not original.strip():
                continue
            masked, _ = masker.apply(original)
            unit_id = f"{element.element_id}:{start}"
            sources[unit_id] = _UnitSource(element, start, end)
            units.append(
                AtomicUnit(
                    unit_id=unit_id,
                    kind=_UNIT_KIND.get(element.role, UnitKind.PARAGRAPH),
                    text=masked,
                    token_count=max(1, tokenizer.count(masked)),
                    spans=(
                        SourceSpan(
                            source_ref=element.element_id,
                            start_cp=start,
                            end_cp_exclusive=end,
                            role=SpanRole.PRIMARY,
                            evidence_ref=str(element.evidence_ref.get("object_id")),
                            evidence_checksum=sha256(original.encode("utf-8")).hexdigest(),
                        ),
                    ),
                )
            )
    groups = pack_units(tuple(units), policy)
    drafts: list[ChunkDraft] = []
    for ordinal, group in enumerate(groups):
        overlap: tuple[_UnitSource, int, int] | None = None
        if ordinal > 0 and policy.overlap_tokens > 0:
            previous = sources[groups[ordinal - 1].units[-1].unit_id]
            budget = fit_overlap(
                primary_tokens=group.primary_tokens + header_tokens,
                context_tokens=group.context_tokens,
                requested_overlap=policy.overlap_tokens,
                hard_max_tokens=policy.hard_max_tokens + header_tokens,
            )
            original = previous.original
            selection = select_overlap_suffix(
                tuple(tokenizer.tokenize(original).codepoint_offsets), requested_tokens=budget
            )
            if selection is not None and selection.text_end_cp_exclusive > selection.text_start_cp:
                overlap = (
                    previous,
                    previous.start + selection.text_start_cp,
                    previous.start + selection.text_end_cp_exclusive,
                )
        ordered_lines: list[tuple[str, SourceElement, int, int]] = []
        if overlap is not None:
            ordered_lines.append(("OVERLAP", overlap[0].element, overlap[1], overlap[2]))
        for unit in group.context_units:
            source = sources[unit.unit_id]
            ordered_lines.append(("DEPENDENCY_CONTEXT", source.element, source.start, source.end))
        for unit in group.units:
            source = sources[unit.unit_id]
            ordered_lines.append(("PRIMARY", source.element, source.start, source.end))
        text_parts: list[str] = []
        cursor = 0
        if header_text:
            text_parts.append(header_text)
            cursor = len(header_text)
        header_length = cursor
        lines: list[RenderedLine] = []
        masked_count = 0
        for role, element, start, end in ordered_lines:
            if text_parts:
                text_parts.append(separator)
                cursor += len(separator)
            original = element.text[start:end]
            masked, raw_pieces = masker.apply(original)
            pieces: list[Piece] = []
            render_cursor = cursor
            for source_start, source_end, kind in raw_pieces:
                width = len(masker.token) if kind == "MASK_TOKEN" else source_end - source_start
                pieces.append(
                    Piece(
                        render_cursor,
                        render_cursor + width,
                        kind,
                        start + source_start,
                        start + source_end,
                    )
                )
                masked_count += kind == "MASK_TOKEN"
                render_cursor += width
            lines.append(
                RenderedLine(
                    element_id=element.element_id,
                    ordered_index=element.ordered_index,
                    span_role=role,
                    source_start=start,
                    source_end=end,
                    text=masked,
                    render_start=cursor,
                    render_end=cursor + len(masked),
                    pieces=tuple(pieces),
                    evidence_ref=element.evidence_ref,
                    source_checksum=sha256(original.encode("utf-8")).hexdigest(),
                )
            )
            text_parts.append(masked)
            cursor += len(masked)
        text = "".join(text_parts)
        token_count = tokenizer.count(text)
        overlap_tokens = (
            tokenizer.count(lines[0].text) if lines and lines[0].span_role == "OVERLAP" else 0
        )
        under_min = None
        if group.primary_tokens < policy.min_tokens:
            under_min = "DOCUMENT_TOO_SHORT" if len(groups) == 1 else "TRAILING_REMAINDER"
        drafts.append(
            ChunkDraft(
                ordinal=ordinal,
                text=text,
                header_text=header_text,
                header_length=header_length,
                lines=tuple(lines),
                token_count=token_count,
                primary_tokens=group.primary_tokens,
                context_tokens=header_tokens + group.context_tokens + overlap_tokens,
                section_path=sources[group.units[0].unit_id].element.section_path,
                under_min_reason=under_min,
                oversized=token_count > int(config["hard_max_tokens"]),
                incomplete_context=group.incomplete_context,
                masked_count=masked_count,
            )
        )
    return drafts, exclusions


__all__ = [
    "ChunkDraft",
    "Exclusion",
    "Masker",
    "Piece",
    "RenderedLine",
    "SourceElement",
    "build_chunks",
    "effective_policy",
]
