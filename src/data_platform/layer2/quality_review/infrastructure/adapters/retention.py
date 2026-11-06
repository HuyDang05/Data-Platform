class InMemoryRetentionAdapter:
    def __init__(self) -> None:
        self.references: set[tuple[str, str]] = set()
        self.lifecycle: list[tuple[str, str, str]] = []

    def is_referenced(self, organization_id: str, reference_id: str) -> bool:
        return (organization_id, reference_id) in self.references

    def apply_lifecycle(self, organization_id: str, reference_id: str, action: str) -> None:
        self.lifecycle.append((organization_id, reference_id, action))


__all__ = ["InMemoryRetentionAdapter"]
