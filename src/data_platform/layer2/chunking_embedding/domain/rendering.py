"""Versioned rendering, masking and exact prepared-input accounting."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RenderMode(StrEnum):
    DOCUMENT = "DOCUMENT"
    RECORD = "RECORD"
    TABLE = "TABLE"
    SEMANTIC = "SEMANTIC"


@dataclass(frozen=True, slots=True)
class RenderSegment:
    kind: str
    text: str
    source_ref: str | None = None


@dataclass(frozen=True, slots=True)
class RenderedText:
    text: str
    segments: tuple[tuple[int, int, RenderSegment], ...]


@dataclass(frozen=True, slots=True)
class PreparedInput:
    text: str
    token_count: int
    byte_count: int
    prefix_tokens: int
    special_tokens: int
    context_tokens: int


def render_segments(segments: tuple[RenderSegment, ...], *, separator: str = "\n") -> RenderedText:
    text_parts: list[str] = []
    mapped: list[tuple[int, int, RenderSegment]] = []
    cursor = 0
    for index, segment in enumerate(segments):
        if index:
            text_parts.append(separator)
            cursor += len(separator)
        start = cursor
        text_parts.append(segment.text)
        cursor += len(segment.text)
        mapped.append((start, cursor, segment))
    return RenderedText("".join(text_parts), tuple(mapped))


def mask_codepoint_ranges(
    text: str, ranges: tuple[tuple[int, int], ...], *, mask: str = "[MASK]"
) -> str:
    previous = 0
    parts: list[str] = []
    for start, end in sorted(ranges):
        if start < previous or end <= start or end > len(text):
            raise ValueError("mask ranges must be ordered, non-overlapping code-point intervals")
        parts.extend((text[previous:start], mask))
        previous = end
    parts.append(text[previous:])
    return "".join(parts)


def prepare_input(
    rendered: str, *, prefix: str, context: str, tokenize: object, add_special_tokens: bool = True
) -> PreparedInput:
    if not callable(tokenize):
        raise TypeError("tokenize must be callable")
    prefix_tokens = len(tokenize(prefix)) if prefix else 0
    context_tokens = len(tokenize(context)) if context else 0
    special_tokens = 2 if add_special_tokens else 0
    separator = "\n" if context and rendered else ""
    body = f"{prefix}{context}{separator}{rendered}"
    count = len(tokenize(body, add_special_tokens=add_special_tokens))
    return PreparedInput(
        body, count, len(body.encode("utf-8")), prefix_tokens, special_tokens, context_tokens
    )


__all__ = [
    "PreparedInput",
    "RenderMode",
    "RenderSegment",
    "RenderedText",
    "mask_codepoint_ranges",
    "prepare_input",
    "render_segments",
]
