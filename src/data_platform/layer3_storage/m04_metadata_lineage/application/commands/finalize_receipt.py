from ...domain.receipts import MaterializationReceipt, ReceiptCandidate, finalize_receipt
from ...ports.persistence import CatalogRepository


class FinalizeReceipt:
    def __init__(self, repository: CatalogRepository) -> None:
        self._repository = repository

    def execute(self, job_id: str, candidate: ReceiptCandidate) -> MaterializationReceipt:
        receipt = finalize_receipt(candidate)
        self._repository.save_receipt(job_id, receipt)
        return receipt


__all__ = ["FinalizeReceipt"]
