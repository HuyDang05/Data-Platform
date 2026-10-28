from collections.abc import Callable

from data_platform.layer2.entity_resolution.ports import StatusOutbox


class OutboxDispatcher:
    def __init__(
        self, outbox: StatusOutbox, publish: Callable[[bytes], bool], *, max_attempts: int = 5
    ) -> None:
        self.outbox, self.publish, self.max_attempts = outbox, publish, max_attempts

    def dispatch(self, limit: int = 100) -> int:
        sent = 0
        for receipt_id, payload in self.outbox.pending(limit):
            for _ in range(self.max_attempts):
                if self.publish(payload):
                    self.outbox.acknowledge(receipt_id)
                    sent += 1
                    break
        return sent
