from collections.abc import Callable
from typing import Any, cast

import pytest

from data_platform.foundation.infrastructure.health.probes import catalog_capability
from data_platform.layer3.metadata_lineage.composition import MetadataLineageComposition
from data_platform.layer3.metadata_lineage.infrastructure.db.models import (
    OUTBOX,
    RECONCILIATION_CURSORS,
)
from data_platform.layer3.metadata_lineage.infrastructure.messaging.outbox import (
    OutboxMessage,
    OutboxPublisher,
)
from data_platform.layer3.metadata_lineage.workers.tasks import (
    INTAKE_TASK,
    RECONCILE_TASK,
    ROUTE_RESULT_TASK,
    register_metadata_lineage_tasks,
)


class FakeCelery:
    def __init__(self) -> None:
        self.tasks: dict[str, Callable[..., object]] = {}
        self.options: dict[str, dict[str, Any]] = {}

    def task(self, **options: Any) -> Callable[[Callable[..., object]], Callable[..., object]]:
        def decorate(function: Callable[..., object]) -> Callable[..., object]:
            self.tasks[options["name"]] = function
            self.options[options["name"]] = options
            return function

        return decorate


class Command:
    def __init__(self) -> None:
        self.configured = False

    def execute(self, *_: object) -> object:
        return None


@pytest.mark.integration
def test_workers_ack_late_use_bounded_retry_and_propagate_failures() -> None:
    celery = FakeCelery()
    composition = MetadataLineageComposition(
        "AVAILABLE",
        register_manifest=cast(Any, Command()),
        resync_manifest=cast(Any, Command()),
        coordinate=cast(Any, Command()),
        record_route_result=cast(Any, Command()),
        reconcile=cast(Any, Command()),
        publish_outbox=cast(Any, Command()),
    )

    def fail(_: object) -> object:
        raise RuntimeError("retry")

    register_metadata_lineage_tasks(cast(Any, celery), composition, reconcile=fail)

    assert celery.options[INTAKE_TASK]["acks_late"] is True
    assert ROUTE_RESULT_TASK in celery.tasks
    assert all(options["acks_late"] is True for options in celery.options.values())
    assert all(options["retry_kwargs"] == {"max_retries": 5} for options in celery.options.values())
    assert (
        celery.options[INTAKE_TASK]["soft_time_limit"],
        celery.options[INTAKE_TASK]["time_limit"],
    ) == (120, 150)
    assert all(
        (options["soft_time_limit"], options["time_limit"]) == (30, 45)
        for name, options in celery.options.items()
        if name != INTAKE_TASK
    )
    # Use cases own their transactions; a failing handler propagates so Celery retries.
    with pytest.raises(RuntimeError, match="retry"):
        celery.tasks[RECONCILE_TASK]({})


def test_registration_requires_available_coordination() -> None:
    with pytest.raises(ValueError, match="available L3-M04 composition"):
        register_metadata_lineage_tasks(
            cast(Any, FakeCelery()), MetadataLineageComposition("WAITING_FOR_DEPENDENCY")
        )


@pytest.mark.integration
def test_outbox_rejects_payload_leaks_and_health_is_truthful() -> None:
    published: list[OutboxMessage] = []
    publisher = OutboxPublisher(published.append)
    safe = OutboxMessage("event-1", "HEAD_ADVANCED", "org-a", "scope-a", {"version": 2})
    publisher.publish(safe)
    assert published == [safe]
    with pytest.raises(ValueError, match="UNSAFE_OUTBOX_PAYLOAD"):
        publisher.publish(OutboxMessage("event-2", "BAD", "org-a", "scope-a", {"secret": "no"}))
    assert catalog_capability(None, configured=False, migrated=False) == "NOT_CONFIGURED"
    assert catalog_capability(None, configured=True, migrated=False) == "NOT_MIGRATED"
    assert catalog_capability(None, configured=True, migrated=True) == "WAITING_FOR_DEPENDENCY"
    assert [column.name for column in OUTBOX.primary_key.columns] == ["event_id"]
    assert {column.name for column in RECONCILIATION_CURSORS.primary_key.columns} == {
        "organization_id",
        "cursor_kind",
        "partition_key",
    }
