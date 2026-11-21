from ...ports.audit import Authorizer, require_authorized
from ...ports.persistence import CatalogRepository
from ...public.v1.head import HeadReadRequestV1, HeadReadResultV1


class ResolveHead:
    def __init__(self, repository: CatalogRepository, authorizer: Authorizer) -> None:
        self._repository = repository
        self._authorizer = authorizer

    def execute(self, request: HeadReadRequestV1) -> HeadReadResultV1:
        require_authorized(
            self._authorizer,
            request.organization_id,
            request.principal_id,
            request.purpose_code,
            "READ_HEAD",
        )
        head = self._repository.get_head(request.organization_id, request.scope_key)
        if head is None:
            return HeadReadResultV1(
                organization_id=request.organization_id,
                scope_key=request.scope_key,
                status="NOT_FOUND",
            )
        lifecycle = self._repository.manifest_lifecycle(
            head.organization_id, head.manifest_id, head.manifest_version
        )
        if lifecycle == "REVOKED":
            # The owner revoked the current manifest; stores revoked it too. Nothing is current
            # until a newer manifest completes and replaces this head.
            return HeadReadResultV1(
                organization_id=head.organization_id,
                scope_key=head.scope_key,
                status="REVOKED",
                manifest_id=head.manifest_id,
                manifest_version=head.manifest_version,
                manifest_checksum=head.manifest_checksum,
                safe_error_code="MANIFEST_REVOKED",
            )
        if request.expected_head_token is not None and request.expected_head_token != head.token:
            return HeadReadResultV1(
                organization_id=request.organization_id,
                scope_key=request.scope_key,
                status="NOT_READY",
                safe_error_code="HEAD_TOKEN_MISMATCH",
            )
        return HeadReadResultV1(
            organization_id=head.organization_id,
            scope_key=head.scope_key,
            status="CURRENT",
            manifest_id=head.manifest_id,
            manifest_version=head.manifest_version,
            manifest_checksum=head.manifest_checksum,
            receipt_id=head.receipt_id,
            receipt_checksum=head.receipt_checksum,
            head_token=head.token,
        )


__all__ = ["ResolveHead"]
