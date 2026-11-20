from .store_common import CallbackStoreAdapter


class M01CuratedAdapter(CallbackStoreAdapter):
    def __init__(self, **callbacks: object) -> None:
        super().__init__("L3-M01", **callbacks)  # type: ignore[arg-type]


__all__ = ["M01CuratedAdapter"]
