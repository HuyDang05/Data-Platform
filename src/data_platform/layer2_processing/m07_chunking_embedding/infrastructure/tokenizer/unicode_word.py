"""Deterministic Unicode word/punctuation tokenizer used to *count* chunk tokens.

It is model-neutral on purpose: one chunk set is built once and then embedded
by several profiles (LEXICAL now, a dense model later), so chunk boundaries
must not depend on any one model's sub-word vocabulary.  Vietnamese syllables
are space separated, so one syllable is one token.
"""

from __future__ import annotations

import re
from hashlib import sha256

from ...ports.tokenizer import Tokenization

_TOKEN = re.compile(r"\w+|[^\w\s]", flags=re.UNICODE)


class UnicodeWordTokenizer:
    tokenizer_id = "m07-unicode-word-v1"
    fingerprint = sha256(b"m07-unicode-word-tokenizer-v1:\\w+|[^\\w\\s]").hexdigest()
    execution_kind = "LEXICAL"

    def tokenize(self, text: str, *, add_special_tokens: bool = False) -> Tokenization:
        matches = tuple(_TOKEN.finditer(text))
        offsets = tuple((match.start(), match.end()) for match in matches)
        ids = tuple(
            int.from_bytes(sha256(match.group().encode("utf-8")).digest()[:4], "big")
            for match in matches
        )
        return Tokenization(ids, offsets, self.fingerprint)

    def count(self, text: str) -> int:
        return sum(1 for _ in _TOKEN.finditer(text))

    def __call__(self, text: str, *, add_special_tokens: bool = False) -> tuple[int, ...]:
        return self.tokenize(text, add_special_tokens=add_special_tokens).token_ids


__all__ = ["UnicodeWordTokenizer"]
