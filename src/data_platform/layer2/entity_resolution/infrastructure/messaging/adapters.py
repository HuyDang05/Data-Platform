class InMemoryStatusOutbox:
    def __init__(self) -> None:
        self.messages: list[tuple[str, bytes]] = []

    def append(self, organization_id: str, payload: bytes) -> str:
        receipt = f"{organization_id}:{len(self.messages)}"
        self.messages.append((receipt, payload))
        return receipt

    def pending(self, limit: int) -> tuple[tuple[str, bytes], ...]:
        return tuple(self.messages[:limit])

    def acknowledge(self, receipt_id: str) -> None:
        self.messages = [message for message in self.messages if message[0] != receipt_id]
