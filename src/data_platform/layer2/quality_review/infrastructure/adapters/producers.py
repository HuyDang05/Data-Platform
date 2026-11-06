class PublicProducerReader:
    def __init__(self, values: dict[tuple[str, str], object]) -> None:
        self.values = values

    def read_sealed_set(self, organization_id: str, reference_id: str) -> object:
        return self.values[(organization_id, reference_id)]

    def resolve_evidence(self, organization_id: str, reference_id: str) -> object:
        return self.values[(organization_id, reference_id)]


__all__ = ["PublicProducerReader"]
