from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True, slots=True)
class StorePageCommand:
    organization_id: str
    route_key: str
    page_number: int
    page_checksum: str
    expected_item_count: int
    expected_item_root: str


@dataclass(frozen=True, slots=True)
class StoreVerification:
    store_module: Literal["L3-M01", "L3-M02", "L3-M03"]
    state: Literal["VERIFIED", "MISSING", "CONFLICT"]
    item_count: int
    item_root: str
    projection_version: int = 0


class StoreWriter(Protocol):
    store_module: str

    def apply_page(self, command: StorePageCommand) -> None: ...
    def verify_page(self, command: StorePageCommand) -> StoreVerification: ...
    def apply_visibility(
        self,
        organization_id: str,
        scope_key: str,
        manifest_id: str,
        manifest_version: int,
        receipt_checksum: str,
    ) -> int: ...


__all__ = ["StorePageCommand", "StoreVerification", "StoreWriter"]
