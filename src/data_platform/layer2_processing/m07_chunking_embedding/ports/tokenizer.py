"""Tokenizer and safe segmentation boundaries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class Tokenization:
    token_ids: tuple[int, ...]
    codepoint_offsets: tuple[tuple[int, int], ...]
    fingerprint: str


class TokenizerPort(Protocol):
    fingerprint: str

    def tokenize(self, text: str, *, add_special_tokens: bool = False) -> Tokenization: ...


class SegmenterPort(Protocol):
    version: str

    def sentence_boundaries(self, text: str) -> tuple[int, ...]: ...
    def syntax_boundaries(self, text: str, language: str) -> tuple[int, ...]: ...


__all__ = ["SegmenterPort", "Tokenization", "TokenizerPort"]
