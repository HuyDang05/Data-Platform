from collections.abc import Callable

from ...ports.store_writers import StorePageCommand, StoreVerification


class CallbackStoreAdapter:
    def __init__(
        self,
        store_module: str,
        *,
        apply_page: Callable[[StorePageCommand], None],
        verify_page: Callable[[StorePageCommand], StoreVerification],
        apply_visibility: Callable[[str, str, str, int, str], int],
    ) -> None:
        self.store_module = store_module
        self._apply = apply_page
        self._verify = verify_page
        self._visibility = apply_visibility

    def apply_page(self, command: StorePageCommand) -> None:
        self._apply(command)

    def verify_page(self, command: StorePageCommand) -> StoreVerification:
        result = self._verify(command)
        if result.store_module != self.store_module:
            raise ValueError("STORE_VERIFICATION_MODULE_MISMATCH")
        return result

    def apply_visibility(
        self,
        organization_id: str,
        scope_key: str,
        manifest_id: str,
        manifest_version: int,
        receipt_checksum: str,
    ) -> int:
        return self._visibility(
            organization_id, scope_key, manifest_id, manifest_version, receipt_checksum
        )


__all__ = ["CallbackStoreAdapter"]
