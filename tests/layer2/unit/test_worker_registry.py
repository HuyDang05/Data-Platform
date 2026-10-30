from collections.abc import Callable
from typing import Any

import pytest

from data_platform.layer2.worker_registry import (
    LAYER2_STEP_WORKER_ROUTES,
    register_layer2_step_workers,
)


class _Celery:
    def __init__(self) -> None:
        self.registered: dict[str, tuple[str, Callable[[str], object]]] = {}

    def task(self, **options: Any) -> Callable[[Callable[[str], object]], Callable[[str], object]]:
        def decorate(handler: Callable[[str], object]) -> Callable[[str], object]:
            self.registered[str(options["name"])] = (str(options["queue"]), handler)
            assert options["acks_late"] is True
            assert options["ignore_result"] is True
            return handler

        return decorate


def test_registers_m03_m04_m05_step_workers_on_owned_queues() -> None:
    celery = _Celery()
    seen: list[tuple[str, str]] = []
    handlers = {
        module: (lambda payload, owner=module: seen.append((owner, payload)))
        for module in LAYER2_STEP_WORKER_ROUTES
    }

    registered = register_layer2_step_workers(celery, handlers)

    assert registered == frozenset({"L2-M03", "L2-M04", "L2-M05"})
    assert {name: queue for name, (queue, _handler) in celery.registered.items()} == {
        "layer2.m03.process_step": "layer2.m03.document-extraction.v1",
        "layer2.m04.process_step": "layer2.m04.normalization.v1",
        "layer2.m05.process_step": "layer2.m05.entity-resolution.v1",
    }
    for name, (_queue, handler) in celery.registered.items():
        handler(name)
    assert seen == [
        ("L2-M03", "layer2.m03.process_step"),
        ("L2-M04", "layer2.m04.process_step"),
        ("L2-M05", "layer2.m05.process_step"),
    ]


def test_registration_fails_closed_when_a_module_handler_is_missing() -> None:
    with pytest.raises(ValueError, match="missing Layer 2 step worker handlers: L2-M05"):
        register_layer2_step_workers(
            _Celery(),
            {
                "L2-M03": lambda _payload: None,
                "L2-M04": lambda _payload: None,
            },
        )
