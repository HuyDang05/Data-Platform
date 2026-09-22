"""Persistence boundary for review tasks."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol
from uuid import UUID

from data_platform.layer1.domain.review_task import ReviewTask


class ReviewStore(Protocol):
    def insert_review_task(self, task: ReviewTask) -> None: ...

    def load_review_task(self, tenant_id: str, task_id: UUID) -> ReviewTask | None: ...

    def bump_review_task_version(
        self, tenant_id: str, task_id: UUID, expected_version: int
    ) -> ReviewTask: ...

    def list_review_tasks(self, tenant_id: str) -> Sequence[ReviewTask]: ...

    def find_review_task_by_idempotency(
        self, tenant_id: str, idempotency_key: str
    ) -> ReviewTask | None: ...

    def find_active_review_bundle(
        self,
        tenant_id: str,
        *,
        asset_id: UUID,
        asset_version: int,
        input_fingerprint: str,
        policy_version: str,
        primary_reason_code: str,
    ) -> ReviewTask | None: ...
