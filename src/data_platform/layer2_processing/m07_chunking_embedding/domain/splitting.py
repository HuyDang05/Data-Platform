"""Safe source-preserving split boundaries."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TextPart:
    start_cp: int
    end_cp_exclusive: int
    text: str
    indivisible_oversize: bool = False


_SENTENCE_END = re.compile(r"(?<=[.!?。！？])\s+")  # noqa: RUF001 - intentional Unicode punctuation


def sentence_boundaries(text: str) -> tuple[int, ...]:
    return tuple(match.end() for match in _SENTENCE_END.finditer(text))


def syntax_boundaries(text: str) -> tuple[int, ...]:
    boundaries = {match.end() for match in re.finditer(r"[\n,;{}\[\]]+", text)}
    return tuple(sorted(boundaries))


def split_text(
    text: str,
    *,
    max_tokens: int,
    token_offsets: tuple[tuple[int, int], ...],
    safe_boundaries: tuple[int, ...] = (),
    indivisible: bool = False,
) -> tuple[TextPart, ...]:
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    if len(token_offsets) <= max_tokens:
        return (TextPart(0, len(text), text),) if text else ()
    if indivisible:
        return (TextPart(0, len(text), text, True),)
    allowed = set(safe_boundaries) | set(sentence_boundaries(text)) | set(syntax_boundaries(text))
    parts: list[TextPart] = []
    token_index = 0
    start_cp = 0
    while token_index < len(token_offsets):
        next_index = min(token_index + max_tokens, len(token_offsets))
        if next_index == len(token_offsets):
            end_cp = len(text)
        else:
            proposed = token_offsets[next_index - 1][1]
            candidates = [point for point in allowed if start_cp < point <= proposed]
            end_cp = max(candidates) if candidates else proposed
            while next_index > token_index and token_offsets[next_index - 1][1] > end_cp:
                next_index -= 1
            if next_index == token_index:
                next_index = token_index + max_tokens
                end_cp = token_offsets[next_index - 1][1]
        parts.append(TextPart(start_cp, end_cp, text[start_cp:end_cp]))
        start_cp = end_cp
        token_index = next_index
    return tuple(parts)


__all__ = ["TextPart", "sentence_boundaries", "split_text", "syntax_boundaries"]
