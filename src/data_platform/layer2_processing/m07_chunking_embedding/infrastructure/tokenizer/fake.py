"""Explicit deterministic TEST_FAKE tokenizer for fixtures only."""

from __future__ import annotations

import re
from hashlib import sha256

from ...ports.tokenizer import Tokenization


class FakeTokenizer:
    fingerprint = sha256(b"m07-test-fake-tokenizer-v1").hexdigest()
    execution_kind = "TEST_FAKE"

    def tokenize(self, text: str, *, add_special_tokens: bool = False) -> Tokenization:
        matches = tuple(re.finditer(r"\w+|[^\w\s]", text, flags=re.UNICODE))
        offsets = tuple((match.start(), match.end()) for match in matches)
        ids = tuple(
            int.from_bytes(sha256(match.group().encode("utf-8")).digest()[:4], "big")
            for match in matches
        )
        if add_special_tokens:
            ids = (1, *ids, 2)
            offsets = ((0, 0), *offsets, (len(text), len(text)))
        return Tokenization(ids, offsets, self.fingerprint)

    def __call__(self, text: str, *, add_special_tokens: bool = False) -> tuple[int, ...]:
        return self.tokenize(text, add_special_tokens=add_special_tokens).token_ids


__all__ = ["FakeTokenizer"]
