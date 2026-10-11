"""M01 worker adapters."""

from data_platform.layer1.source_registry.workers.outbox_task import (
    OUTBOX_TASK_NAME,
    register_outbox_task,
)

__all__ = ["OUTBOX_TASK_NAME", "register_outbox_task"]
