"""Safe L2-M04 domain failures."""


class NormalizationError(Exception):
    def __init__(self, code: str, classification: str = "NON_RETRYABLE") -> None:
        self.code = code
        self.classification = classification
        super().__init__(code)


class BindingMismatch(NormalizationError):
    def __init__(self) -> None:
        super().__init__("L2-M04-BINDING-MISMATCH")


class BoundExceeded(NormalizationError):
    def __init__(self, code: str = "L2-M04-BOUND-EXCEEDED") -> None:
        super().__init__(code, "RETRYABLE_FROM_CHECKPOINT")


__all__ = ["BindingMismatch", "BoundExceeded", "NormalizationError"]
