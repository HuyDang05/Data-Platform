from .store_common import CallbackStoreAdapter


class M03GraphAdapter(CallbackStoreAdapter):
    def __init__(self, **callbacks: object) -> None:
        super().__init__("L3-M03", **callbacks)  # type: ignore[arg-type]


__all__ = ["M03GraphAdapter"]
