from .store_common import CallbackStoreAdapter


class M02VectorAdapter(CallbackStoreAdapter):
    def __init__(self, **callbacks: object) -> None:
        super().__init__("L3-M02", **callbacks)  # type: ignore[arg-type]


__all__ = ["M02VectorAdapter"]
