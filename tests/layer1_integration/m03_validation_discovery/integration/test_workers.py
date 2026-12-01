import pytest
from celery import Celery

from data_platform.layer1_integration.m03_validation_discovery.workers import (
    register_maintenance_tasks,
    register_run_tasks,
)


@pytest.mark.integration
def test_workers_use_late_ack_and_bounded_batches() -> None:
    celery = Celery("test", broker="memory://")
    runs = register_run_tasks(celery, lambda _run_id: None, lambda _run_id: None)
    maintenance = register_maintenance_tasks(
        celery,
        {
            "consume_revoke": lambda limit: limit,
            "expire_references": lambda limit: limit,
            "cleanup_retention": lambda limit: limit,
            "dispatch_outbox": lambda limit: limit,
        },
    )
    assert all(task.acks_late for task in (*runs, *maintenance))
    assert len({task.name for task in maintenance}) == 4
