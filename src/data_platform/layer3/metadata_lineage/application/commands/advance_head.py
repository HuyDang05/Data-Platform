from ...domain.membership import HeadCandidate, MaterializedHead, advance_head
from ...ports.persistence import CatalogRepository
from ...ports.store_writers import StoreWriter


class AdvanceHead:
    def __init__(self, repository: CatalogRepository, stores: tuple[StoreWriter, ...]) -> None:
        self._repository = repository
        self._stores = stores

    def execute(self, candidate: HeadCandidate) -> MaterializedHead:
        current = self._repository.get_head(candidate.organization_id, candidate.scope_key)
        updated = advance_head(current, candidate)
        if updated is current:
            return current
        for store in self._stores:
            store.apply_visibility(
                candidate.organization_id,
                candidate.scope_key,
                candidate.manifest_id,
                candidate.manifest_version,
                candidate.receipt_checksum,
            )
        if not self._repository.compare_and_set_head(current, updated):
            winner = self._repository.get_head(candidate.organization_id, candidate.scope_key)
            if winner is None:
                raise RuntimeError("HEAD_CAS_FAILED")
            return winner
        return updated


__all__ = ["AdvanceHead"]
