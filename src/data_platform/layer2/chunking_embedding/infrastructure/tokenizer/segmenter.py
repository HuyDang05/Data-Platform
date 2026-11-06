"""Versioned deterministic sentence/code/JSON segmenter."""

from __future__ import annotations

from ...domain.splitting import sentence_boundaries, syntax_boundaries


class DeterministicSegmenter:
    version = "m07-segmenter-v1"

    def sentence_boundaries(self, text: str) -> tuple[int, ...]:
        return sentence_boundaries(text)

    def syntax_boundaries(self, text: str, language: str) -> tuple[int, ...]:
        if language.lower() not in {"json", "python", "javascript", "typescript", "sql", "text"}:
            return ()
        return syntax_boundaries(text)


__all__ = ["DeterministicSegmenter"]
