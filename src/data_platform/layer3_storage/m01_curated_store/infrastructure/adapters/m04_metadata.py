from data_platform.layer3_storage.m01_curated_store.ports.reference_validation import (
    ReferenceValidationResult,
)
from data_platform.layer3_storage.m04_metadata_lineage.infrastructure.authority import (
    CatalogAuthorityClient,
)


class M04ReferenceValidationAdapter:
    def __init__(self, client: CatalogAuthorityClient) -> None:
        self._client = client

    def validate(
        self,
        *,
        organization_id: str,
        receipt_id: str,
        receipt_checksum: str,
        reference_set_root: str,
        reference_ids: tuple[str, ...],
    ) -> ReferenceValidationResult:
        answer = self._client.validate_references(
            organization_id=organization_id,
            receipt_id=receipt_id,
            receipt_checksum=receipt_checksum,
            reference_set_root=reference_set_root,
            reference_ids=reference_ids,
        )
        return ReferenceValidationResult(
            bool(answer["valid"]), tuple(answer["resolved_reference_ids"]), answer.get("safe_code")
        )


__all__ = ["M04ReferenceValidationAdapter"]
