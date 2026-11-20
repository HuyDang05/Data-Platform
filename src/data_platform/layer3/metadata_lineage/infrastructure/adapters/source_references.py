from collections.abc import Callable

from ...ports.source_evidence import ReferenceValidation


class PublicSourceEvidenceAdapter:
    def __init__(
        self, read: Callable[[str, str, str, tuple[str, ...]], ReferenceValidation]
    ) -> None:
        self._read = read

    def validate(
        self,
        organization_id: str,
        manifest_id: str,
        artifact_id: str,
        reference_ids: tuple[str, ...],
    ) -> ReferenceValidation:
        result = self._read(organization_id, manifest_id, artifact_id, reference_ids)
        if not result.required_links_complete and not result.missing_codes:
            raise ValueError("MISSING_REFERENCE_CODES_REQUIRED")
        return result


__all__ = ["PublicSourceEvidenceAdapter"]
