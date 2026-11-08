"""Tenant-scoped management projections over the durable L2-M08 authority."""

from collections.abc import Callable
from typing import Any, cast

from pydantic import TypeAdapter

from data_platform.layer2.quality_review.ports.persistence import UnitOfWork

UnitOfWorkFactory = Callable[[], UnitOfWork]


class Layer2QualityRuntime:
    """Read M08 state through its owner UoW; local dictionaries are test-only."""

    __slots__ = ("_uow_factory", "effects", "manifests", "reports", "tasks")

    def __init__(
        self,
        uow_factory: UnitOfWorkFactory | None = None,
        *,
        test_mode: bool = False,
    ) -> None:
        if uow_factory is None and not test_mode:
            raise ValueError("durable M08 unit of work is required")
        self._uow_factory = uow_factory
        self.reports: dict[tuple[str, str], Any] = {}
        self.tasks: dict[tuple[str, str], Any] = {}
        self.effects: dict[tuple[str, str], Any] = {}
        self.manifests: dict[tuple[str, str], Any] = {}

    @classmethod
    def for_test(cls) -> "Layer2QualityRuntime":
        """Create the explicit process-local projection used by isolated API tests."""
        return cls(test_mode=True)

    @staticmethod
    def project(value: Any) -> dict[str, object]:
        if hasattr(value, "model_dump"):
            return cast(dict[str, object], value.model_dump(mode="json"))
        return cast(
            dict[str, object],
            TypeAdapter(type(value)).dump_python(value, mode="json"),
        )

    def get_report(self, organization_id: str, report_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.reports.get((organization_id, report_id))
        with self._uow_factory() as uow:
            return uow.quality_review.get_report(organization_id, report_id)

    def get_task(self, organization_id: str, task_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.tasks.get((organization_id, task_id))
        with self._uow_factory() as uow:
            return uow.quality_review.get_task(organization_id, task_id)

    def get_effect(self, organization_id: str, outcome_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.effects.get((organization_id, outcome_id))
        with self._uow_factory() as uow:
            return uow.quality_review.get_effect(organization_id, outcome_id)

    def get_manifest(self, organization_id: str, manifest_id: str) -> Any | None:
        if self._uow_factory is None:
            return self.manifests.get((organization_id, manifest_id))
        with self._uow_factory() as uow:
            return uow.publication.get_manifest(organization_id, manifest_id)


__all__ = ["Layer2QualityRuntime", "UnitOfWorkFactory"]
