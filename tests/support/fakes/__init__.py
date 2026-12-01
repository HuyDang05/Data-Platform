from dataclasses import dataclass
from datetime import datetime, timedelta
from hashlib import sha256
from math import sqrt


@dataclass
class FakeClock:
    value: datetime

    def now(self) -> datetime:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += timedelta(seconds=seconds)


class DeterministicEmbedder:
    """Contract-shaped unit vectors; never a substitute for real retrieval quality."""

    def __init__(self, dimension: int = 1024) -> None:
        if dimension < 1:
            raise ValueError("Embedding dimension must be positive")
        self.dimension = dimension

    def encode(self, texts: list[str]) -> list[list[float]]:
        result = []
        for text in texts:
            raw = b"".join(
                sha256(text.encode() + i.to_bytes(4, "big")).digest()
                for i in range((self.dimension + 31) // 32)
            )
            vector = [(b - 127.5) / 127.5 for b in raw[: self.dimension]]
            norm = sqrt(sum(value * value for value in vector))
            result.append([value / norm for value in vector])
        return result


class ScriptedModel:
    def __init__(self, responses: list[object]) -> None:
        self.responses = iter(responses)
        self.calls: list[object] = []

    def generate(self, request: object) -> object:
        self.calls.append(request)
        value = next(self.responses)
        if isinstance(value, Exception):
            raise value
        return value
