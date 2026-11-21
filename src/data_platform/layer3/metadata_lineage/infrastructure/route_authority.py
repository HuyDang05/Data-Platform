"""Store-facing M04 authority for one routed materialization (used by L3-M01/M02/M03)."""

from ..public.v1.route import MaterializationRouteV1, RouteCheckpointV1
from .authority import CatalogAuthorityClient


class RouteAuthorityAdapter:
    def __init__(self, client: CatalogAuthorityClient) -> None:
        self._client = client

    def register_references(
        self, route: MaterializationRouteV1, references: dict[str, tuple[str, ...]]
    ) -> None:
        receipt = route.reference_validation_receipt
        for kind, values in references.items():
            if values:
                self._client.register_evidence(
                    organization_id=route.organization_id,
                    receipt_id=receipt.receipt_id,
                    receipt_checksum=receipt.receipt_checksum,
                    evidence_ids=values,
                    kind=kind,
                )

    def validate(self, route: MaterializationRouteV1, reference_ids: tuple[str, ...]) -> bool:
        receipt = route.reference_validation_receipt
        answer = self._client.validate_references(
            organization_id=route.organization_id,
            receipt_id=receipt.receipt_id,
            receipt_checksum=receipt.receipt_checksum,
            reference_set_root=receipt.reference_set_root,
            reference_ids=reference_ids,
        )
        return bool(answer["valid"])

    def checkpoint(self, route: MaterializationRouteV1) -> RouteCheckpointV1:
        """The durable progress of this route; a fresh route starts at the chain seed."""
        answer = self._client.read_checkpoint(
            route_id=route.route_id, organization_id=route.organization_id
        )
        if answer is None:
            return RouteCheckpointV1.start()
        if answer.get("route_id") != route.route_id:
            raise LookupError("L3_M04_CHECKPOINT_BINDING_MISMATCH")
        return RouteCheckpointV1(
            int(answer["last_committed_page"]),
            str(answer["last_item_root"]),
            int(answer.get("accumulated_count") or 0),
        )

    def acknowledge(
        self, route: MaterializationRouteV1, *, page_number: int, item_root: str, item_count: int
    ) -> None:
        self._client.acknowledge_page(
            route_id=route.route_id,
            organization_id=route.organization_id,
            page_number=page_number,
            item_root=item_root,
            item_count=item_count,
        )


__all__ = ["RouteAuthorityAdapter"]
