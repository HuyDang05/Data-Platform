"""Owner-scoped M08 quality/review repositories for local and SQL compositions."""

from typing import Any, cast

from sqlalchemy import insert, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from data_platform.layer2_processing.m08_quality_review.domain.decisions import (
    ReviewDecision,
    reuse_duplicate,
)
from data_platform.layer2_processing.m08_quality_review.domain.effects import OutcomeEffect
from data_platform.layer2_processing.m08_quality_review.domain.errors import ConflictError
from data_platform.layer2_processing.m08_quality_review.domain.reviews import ReviewTask
from data_platform.layer2_processing.m08_quality_review.domain.rework import ReworkLineage
from data_platform.layer2_processing.m08_quality_review.domain.wait_sets import WaitSet

from .codec import decode, encode, values
from .models import (
    OUTCOME_EFFECTS,
    QUALITY_REPORTS,
    REVIEW_DECISIONS,
    REVIEW_REQUIREMENTS,
    REVIEW_TASKS,
    WAIT_SETS,
)


class InMemoryQualityReviewRepository:
    def __init__(self) -> None:
        self.tasks: dict[tuple[str, str], ReviewTask] = {}
        self.decisions: dict[tuple[str, str], ReviewDecision] = {}
        self.effects: dict[tuple[str, str], OutcomeEffect] = {}
        self.wait_sets: dict[tuple[str, str], WaitSet] = {}
        self.reports: dict[tuple[str, str], Any] = {}
        self.rework_lineages: dict[tuple[str, str], ReworkLineage] = {}

    def get_task(self, organization_id: str, task_id: str) -> ReviewTask | None:
        return self.tasks.get((organization_id, task_id))

    def list_tasks(
        self,
        organization_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[ReviewTask, ...]:
        return tuple(
            task
            for (owner, task_id), task in sorted(self.tasks.items())
            if owner == organization_id and (cursor is None or task_id > cursor)
        )[: min(limit, 100)]

    def save_task(
        self, organization_id: str, task: ReviewTask, *, expected_version: int | None = None
    ) -> None:
        prior = self.get_task(organization_id, task.task_id)
        if expected_version is not None and (prior is None or prior.version != expected_version):
            raise ConflictError("task version conflict")
        self.tasks[(organization_id, task.task_id)] = task

    def get_decision(self, organization_id: str, decision_id: str) -> ReviewDecision | None:
        return self.decisions.get((organization_id, decision_id))

    def add_decision(self, organization_id: str, decision: ReviewDecision) -> None:
        key = (organization_id, decision.decision_id)
        prior = self.decisions.get(key)
        if prior is not None:
            reuse_duplicate(prior, decision.request_hash)
            return
        self.decisions[key] = decision

    def get_effect(self, organization_id: str, outcome_id: str) -> OutcomeEffect | None:
        return self.effects.get((organization_id, outcome_id))

    def save_effect(self, organization_id: str, effect: OutcomeEffect) -> None:
        self.effects[(organization_id, effect.outcome_id)] = effect

    def get_wait_set(self, organization_id: str, wait_set_id: str) -> WaitSet | None:
        return self.wait_sets.get((organization_id, wait_set_id))

    def save_wait_set(
        self, organization_id: str, wait_set: WaitSet, *, expected_version: int | None = None
    ) -> None:
        prior = self.get_wait_set(organization_id, wait_set.wait_set_id)
        if expected_version is not None and (prior is None or prior.version != expected_version):
            raise ConflictError("wait-set version conflict")
        self.wait_sets[(organization_id, wait_set.wait_set_id)] = wait_set

    def get_report(self, organization_id: str, report_id: str) -> Any | None:
        return self.reports.get((organization_id, report_id))

    def save_report(self, organization_id: str, report_id: str, report: Any) -> None:
        prior = self.reports.get((organization_id, report_id))
        if prior is not None and prior != report:
            raise ConflictError("quality report identity conflict")
        self.reports[(organization_id, report_id)] = report

    def get_rework_lineage(self, organization_id: str, root_target_id: str) -> ReworkLineage | None:
        return self.rework_lineages.get((organization_id, root_target_id))

    def save_rework_lineage(
        self,
        organization_id: str,
        lineage: ReworkLineage,
        *,
        expected_cycles: int | None = None,
    ) -> None:
        prior = self.get_rework_lineage(organization_id, lineage.root_target_id)
        if expected_cycles is not None and (
            prior is None or prior.content_cycles != expected_cycles
        ):
            raise ConflictError("rework lineage conflict")
        self.rework_lineages[(organization_id, lineage.root_target_id)] = lineage


class SqlQualityReviewRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def _get(self, table: Any, organization_id: str, identity: str) -> Any | None:
        payload = self._session.execute(
            select(table.c.safe_payload).where(
                table.c.organization_id == organization_id,
                table.c.identity == identity,
            )
        ).scalar_one_or_none()
        return None if payload is None else decode(payload)

    def _insert_immutable(
        self, table: Any, organization_id: str, identity: str, value: Any, *, aggregate: str | None
    ) -> None:
        try:
            with self._session.begin_nested():
                self._session.execute(
                    insert(table).values(
                        **values(organization_id, identity, value, aggregate_id=aggregate)
                    )
                )
        except IntegrityError:
            prior = self._get(table, organization_id, identity)
            if prior is None or encode(prior) != encode(value):
                raise ConflictError("durable identity conflict") from None

    def get_task(self, organization_id: str, task_id: str) -> ReviewTask | None:
        return cast(ReviewTask | None, self._get(REVIEW_TASKS, organization_id, task_id))

    def list_tasks(
        self,
        organization_id: str,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> tuple[ReviewTask, ...]:
        statement = (
            select(REVIEW_TASKS.c.safe_payload)
            .where(REVIEW_TASKS.c.organization_id == organization_id)
            .order_by(REVIEW_TASKS.c.identity)
            .limit(min(limit, 100))
        )
        if cursor is not None:
            statement = statement.where(REVIEW_TASKS.c.identity > cursor)
        payloads = self._session.execute(statement).scalars()
        return tuple(cast(ReviewTask, decode(payload)) for payload in payloads)

    def save_task(
        self, organization_id: str, task: ReviewTask, *, expected_version: int | None = None
    ) -> None:
        if expected_version is None:
            self._insert_immutable(
                REVIEW_TASKS, organization_id, task.task_id, task, aggregate=task.target_id
            )
            return
        payload = values(
            organization_id,
            task.task_id,
            task,
            aggregate_id=task.target_id,
            revision=task.version,
            state=task.state.value,
        )
        mutable = {
            key: value
            for key, value in payload.items()
            if key not in {"organization_id", "identity", "created_at"}
        }
        result = cast(
            CursorResult[Any],
            self._session.execute(
                update(REVIEW_TASKS)
                .where(
                    REVIEW_TASKS.c.organization_id == organization_id,
                    REVIEW_TASKS.c.identity == task.task_id,
                    REVIEW_TASKS.c.revision == expected_version,
                )
                .values(**mutable)
            ),
        )
        if result.rowcount != 1:
            raise ConflictError("task version conflict")

    def get_decision(self, organization_id: str, decision_id: str) -> ReviewDecision | None:
        return cast(
            ReviewDecision | None, self._get(REVIEW_DECISIONS, organization_id, decision_id)
        )

    def add_decision(self, organization_id: str, decision: ReviewDecision) -> None:
        prior = self.get_decision(organization_id, decision.decision_id)
        if prior is not None:
            reuse_duplicate(prior, decision.request_hash)
            return
        self._insert_immutable(
            REVIEW_DECISIONS,
            organization_id,
            decision.decision_id,
            decision,
            aggregate=decision.task_id,
        )

    def get_effect(self, organization_id: str, outcome_id: str) -> OutcomeEffect | None:
        return cast(OutcomeEffect | None, self._get(OUTCOME_EFFECTS, organization_id, outcome_id))

    def save_effect(self, organization_id: str, effect: OutcomeEffect) -> None:
        prior = self.get_effect(organization_id, effect.outcome_id)
        if prior is None:
            self._insert_immutable(
                OUTCOME_EFFECTS,
                organization_id,
                effect.outcome_id,
                effect,
                aggregate=effect.target_id,
            )
            return
        self._session.execute(
            update(OUTCOME_EFFECTS)
            .where(
                OUTCOME_EFFECTS.c.organization_id == organization_id,
                OUTCOME_EFFECTS.c.identity == effect.outcome_id,
            )
            .values(
                safe_payload=encode(effect),
                state=effect.state.value,
                revision=OUTCOME_EFFECTS.c.revision + 1,
            )
        )

    def get_wait_set(self, organization_id: str, wait_set_id: str) -> WaitSet | None:
        return cast(WaitSet | None, self._get(WAIT_SETS, organization_id, wait_set_id))

    def save_wait_set(
        self, organization_id: str, wait_set: WaitSet, *, expected_version: int | None = None
    ) -> None:
        if expected_version is None:
            self._insert_immutable(
                WAIT_SETS, organization_id, wait_set.wait_set_id, wait_set, aggregate=None
            )
            return
        result = cast(
            CursorResult[Any],
            self._session.execute(
                update(WAIT_SETS)
                .where(
                    WAIT_SETS.c.organization_id == organization_id,
                    WAIT_SETS.c.identity == wait_set.wait_set_id,
                    WAIT_SETS.c.revision == expected_version,
                )
                .values(
                    safe_payload=encode(wait_set),
                    state=wait_set.status.value,
                    revision=wait_set.version,
                )
            ),
        )
        if result.rowcount != 1:
            raise ConflictError("wait-set version conflict")

    def get_report(self, organization_id: str, report_id: str) -> Any | None:
        return self._get(QUALITY_REPORTS, organization_id, report_id)

    def save_report(self, organization_id: str, report_id: str, report: Any) -> None:
        self._insert_immutable(QUALITY_REPORTS, organization_id, report_id, report, aggregate=None)

    def get_rework_lineage(self, organization_id: str, root_target_id: str) -> ReworkLineage | None:
        return cast(
            ReworkLineage | None,
            self._get(REVIEW_REQUIREMENTS, organization_id, f"rework:{root_target_id}"),
        )

    def save_rework_lineage(
        self,
        organization_id: str,
        lineage: ReworkLineage,
        *,
        expected_cycles: int | None = None,
    ) -> None:
        identity = f"rework:{lineage.root_target_id}"
        if expected_cycles is None:
            self._insert_immutable(
                REVIEW_REQUIREMENTS,
                organization_id,
                identity,
                lineage,
                aggregate=lineage.root_target_id,
            )
            self._session.execute(
                update(REVIEW_REQUIREMENTS)
                .where(
                    REVIEW_REQUIREMENTS.c.organization_id == organization_id,
                    REVIEW_REQUIREMENTS.c.identity == identity,
                )
                .values(revision=lineage.content_cycles, state="ACTIVE")
            )
            return
        payload = values(
            organization_id,
            identity,
            lineage,
            aggregate_id=lineage.root_target_id,
            revision=lineage.content_cycles,
            state="ACTIVE",
        )
        mutable = {
            key: value
            for key, value in payload.items()
            if key not in {"organization_id", "identity", "created_at"}
        }
        result = cast(
            CursorResult[Any],
            self._session.execute(
                update(REVIEW_REQUIREMENTS)
                .where(
                    REVIEW_REQUIREMENTS.c.organization_id == organization_id,
                    REVIEW_REQUIREMENTS.c.identity == identity,
                    REVIEW_REQUIREMENTS.c.revision == expected_cycles,
                )
                .values(**mutable)
            ),
        )
        if result.rowcount != 1:
            raise ConflictError("rework lineage conflict")


__all__ = ["InMemoryQualityReviewRepository", "SqlQualityReviewRepository"]
