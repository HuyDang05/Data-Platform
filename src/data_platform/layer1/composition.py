"""Production Layer 1 composition boundary.

The runtime is deliberately capability-gated: catalog/readiness can be composed while provider
execution remains unavailable. This module never imports the legacy demo service.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, ClassVar, cast
from uuid import UUID, uuid4

from celery import Celery

from data_platform.foundation.infrastructure.db.session import DatabaseRuntime
from data_platform.layer1.connector_adapters.composition import build_connector_catalog_service
from data_platform.layer1.source_registry.application.models import AccessContext
from data_platform.layer1.source_registry.application.ports.persistence import UnitOfWorkFactory
from data_platform.layer1.source_registry.application.projections import SourceFilter
from data_platform.layer1.source_registry.application.queries.sources import ListSources
from data_platform.layer1.source_registry.infrastructure.db.unit_of_work import SqlUnitOfWork
from data_platform.layer1.validation_discovery.application.durable_workflow import (
    DurableRunCoordinator,
    RunDispatcher,
)
from data_platform.layer1.validation_discovery.domain.runs import RunAggregate
from data_platform.layer1.validation_discovery.domain.values import RunState
from data_platform.layer1.validation_discovery.infrastructure.db.durable_run_store import (
    SqlDurableRunStore,
)
from data_platform.layer1.validation_discovery.workers import register_run_tasks
from data_platform.layer5.management_gateway.application import GatewayService


@dataclass(frozen=True, slots=True)
class Layer1Composition:
    database: DatabaseRuntime
    celery: Celery
    management_gateway: GatewayService
    durable_runs: DurableRunCoordinator
    provider_execution_ready: bool

    @property
    def ready(self) -> bool:
        """Management reads are ready even while all providers remain non-AVAILABLE."""
        return True


def build_layer1_composition(*, database: DatabaseRuntime, celery: Celery) -> Layer1Composition:
    catalog = build_connector_catalog_service()
    source_reader = SourceRegistryQueryFacade(database)
    durable_runs = DurableRunCoordinator(
        SqlDurableRunStore(database.session_factory), CeleryRunDispatcher(celery)
    )

    def fail_unavailable(kind: str, run_id: UUID) -> None:
        def handler(run: RunAggregate) -> RunAggregate:
            return run.finish(
                RunState.FAILED,
                now=datetime.now(UTC),
                code="CONNECTOR_NOT_AVAILABLE",
            )

        durable_runs.execute(
            kind,
            run_id,
            worker_id=f"layer1-{kind}-worker",
            now=datetime.now(UTC),
            handler=handler,
        )

    def execute_validation(run_id: UUID) -> None:
        fail_unavailable("validation", run_id)

    def execute_discovery(run_id: UUID) -> None:
        fail_unavailable("discovery", run_id)

    register_run_tasks(celery, execute_validation, execute_discovery)
    return Layer1Composition(
        database=database,
        celery=celery,
        management_gateway=GatewayService(catalog, source_reader),
        durable_runs=durable_runs,
        provider_execution_ready=any(
            item.runtime_status.value == "AVAILABLE" for item in catalog.list_definitions()
        ),
    )


class CeleryRunDispatcher(RunDispatcher):
    TASKS: ClassVar[dict[str, str]] = {
        "validation": "layer1.m03.execute_validation",
        "discovery": "layer1.m03.execute_discovery",
    }

    def __init__(self, celery: Celery) -> None:
        self._celery = celery

    def dispatch(self, kind: str, run_id: UUID) -> None:
        try:
            task_name = self.TASKS[kind]
        except KeyError as error:
            raise ValueError("unknown run kind") from error
        self._celery.send_task(
            task_name,
            args=[str(run_id)],
            queue="layer1.m03.runs.v1",
            ignore_result=True,
        )


class SourceRegistryQueryFacade:
    """Assembly adapter mapping M01 application projections to public gateway values."""

    def __init__(self, database: DatabaseRuntime) -> None:
        def new_uow() -> SqlUnitOfWork:
            return SqlUnitOfWork(database.session_factory)

        self._list = ListSources(cast(UnitOfWorkFactory, new_uow))

    def list_sources(
        self, organization_id: str, principal_id: str, roles: frozenset[str], page_size: int
    ) -> tuple[list[dict[str, Any]], str | None]:
        context = AccessContext(organization_id, principal_id, roles, uuid4(), uuid4())
        page = self._list.execute(
            SourceFilter(organization_id=organization_id, page_size=page_size), context
        )
        return [asdict(item) for item in page.items], page.next_cursor


__all__ = ["Layer1Composition", "build_layer1_composition"]
