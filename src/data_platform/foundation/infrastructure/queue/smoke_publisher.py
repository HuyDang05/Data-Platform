"""Bounded Celery publisher for reference-only smoke messages."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from uuid import UUID

from celery import Celery

from data_platform.foundation.application.ports.smoke import PublishOutcome
from data_platform.foundation.infrastructure.queue.celery_app import FOUNDATION_QUEUE
from data_platform.shared.kernel.clock import Clock

SMOKE_TASK_NAME = "data_platform.foundation.smoke"


class BoundedSmokePublisher:
    """Try at most three times within both publish and logical deadline budgets."""

    def __init__(
        self,
        app: Celery,
        clock: Clock,
        *,
        timeout_seconds: float,
        max_attempts: int = 3,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if not 0 < timeout_seconds <= 5:
            raise ValueError("smoke publish timeout must be within five seconds")
        if not 1 <= max_attempts <= 3:
            raise ValueError("smoke publish attempts must be between one and three")
        self._app = app
        self._clock = clock
        self._timeout_seconds = timeout_seconds
        self._max_attempts = max_attempts
        self._monotonic = monotonic
        self._sleep = sleep

    def publish(self, message: Mapping[str, object], *, task_id: UUID) -> PublishOutcome:
        started = self._monotonic()
        deadline = datetime.fromisoformat(str(message["deadline_at"]).replace("Z", "+00:00"))
        attempts = 0
        for attempt in range(1, self._max_attempts + 1):
            elapsed = self._monotonic() - started
            if elapsed >= self._timeout_seconds or self._clock.now() >= deadline:
                break
            attempts = attempt
            executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="smoke-publish")
            future = executor.submit(
                self._app.send_task,
                SMOKE_TASK_NAME,
                args=[dict(message)],
                task_id=str(task_id),
                queue=FOUNDATION_QUEUE,
                ignore_result=True,
                retry=False,
            )
            try:
                reserve = min(2.0, self._timeout_seconds * 0.4)
                future.result(timeout=max(0.001, self._timeout_seconds - elapsed - reserve))
            except Exception:
                transport_timed_out = not future.done()
                executor.shutdown(wait=False, cancel_futures=True)
                if transport_timed_out:
                    break
                if attempt == self._max_attempts:
                    break
                remaining = min(
                    self._timeout_seconds - (self._monotonic() - started),
                    (deadline - self._clock.now()).total_seconds(),
                )
                delay = min(float(2 ** (attempt - 1)), remaining)
                if delay <= 0:
                    break
                self._sleep(delay)
                continue
            executor.shutdown(wait=False, cancel_futures=True)
            return PublishOutcome(confirmed=True, attempts=attempts)
        return PublishOutcome(confirmed=False, attempts=attempts)
