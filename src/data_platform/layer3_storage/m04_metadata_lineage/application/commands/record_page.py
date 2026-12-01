from datetime import datetime

from ...domain.checkpoints import LeaseFence, PageCheckpoint
from ...ports.persistence import CatalogRepository
from ...ports.store_writers import StorePageCommand, StoreWriter


class RecordPage:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(
        self,
        job_id: str,
        command: StorePageCommand,
        store: StoreWriter,
        lease: LeaseFence,
        now: datetime,
    ) -> PageCheckpoint:
        verification = store.verify_page(command)
        if verification.state == "CONFLICT":
            raise ValueError("STORE_EFFECT_CONFLICT")
        if verification.state != "VERIFIED":
            store.apply_page(command)
            verification = store.verify_page(command)
        if verification.state != "VERIFIED" or (
            verification.item_count,
            verification.item_root,
        ) != (command.expected_item_count, command.expected_item_root):
            raise ValueError("STORE_EFFECT_NOT_VERIFIED")
        previous = self._repository.get_checkpoint(job_id, command.route_key)
        checkpoint = PageCheckpoint.record(
            previous,
            command.page_number,
            command.page_checksum,
            verification.item_count,
            verification.item_root,
            lease,
            now,
        )
        self._repository.save_checkpoint(job_id, command.route_key, checkpoint)
        return checkpoint


__all__ = ["RecordPage"]
