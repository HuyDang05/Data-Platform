"""Pinned runtime tokenizer verifier."""

from __future__ import annotations

from ...ports.tokenizer import Tokenization


class PinnedRuntimeTokenizer:
    def __init__(self, runtime: object, *, expected_fingerprint: str) -> None:
        if not callable(runtime):
            raise TypeError("tokenizer runtime must be callable")
        self._runtime = runtime
        self.fingerprint = expected_fingerprint

    def tokenize(self, text: str, *, add_special_tokens: bool = False) -> Tokenization:
        result = self._runtime(text, add_special_tokens=add_special_tokens)
        if not isinstance(result, Tokenization):
            raise TypeError("pinned tokenizer must return Tokenization")
        if result.fingerprint != self.fingerprint:
            raise ValueError("tokenizer artifact fingerprint mismatch")
        if len(result.token_ids) != len(result.codepoint_offsets):
            raise ValueError("token IDs and code-point offsets must have exact cardinality")
        if any(
            start < 0 or end < start or end > len(text) for start, end in result.codepoint_offsets
        ):
            raise ValueError("tokenizer returned invalid Unicode offsets")
        return result


__all__ = ["PinnedRuntimeTokenizer"]
