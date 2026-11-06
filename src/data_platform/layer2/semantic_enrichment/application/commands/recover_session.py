"""Recover exact committed state and reconcile uncertain provider effects."""

from data_platform.layer2.semantic_enrichment.domain.invocations import (
    Invocation,
    InvocationState,
)
from data_platform.layer2.semantic_enrichment.ports.model import ModelRunnerPort
from data_platform.layer2.semantic_enrichment.ports.persistence import UnitOfWorkFactory

from ..models import WorkResult


class RecoverSession:
    def __init__(
        self, uow_factory: UnitOfWorkFactory, model_runner: ModelRunnerPort | None = None
    ) -> None:
        self._uow_factory = uow_factory
        self._model_runner = model_runner

    def __call__(self, organization_id: str, session_id: str) -> WorkResult:
        with self._uow_factory() as uow:
            session = uow.store.get_session(organization_id, session_id)
            if session is None:
                return WorkResult("FAILED_TERMINAL", reason_code="SESSION_NOT_FOUND")
            work = uow.store.list_work(organization_id, session_id)
            uncertain = [
                item
                for item in uow.store.list_collection("invocations", organization_id, limit=500)
                if isinstance(item, Invocation) and item.state == InvocationState.UNCERTAIN
            ]
            if uncertain and self._model_runner is None:
                return WorkResult(
                    "WAITING_RECONCILIATION",
                    session_id,
                    reason_code="UNCERTAIN_PROVIDER_EFFECT",
                )
            runner = self._model_runner
            if runner is None:
                return WorkResult("RECOVERED", session_id, root=session.batch_root)
            for invocation in uncertain:
                result = runner.reconcile(invocation.request_key)
                if result is None or result.state == "UNCERTAIN":
                    return WorkResult(
                        "WAITING_RECONCILIATION",
                        session_id,
                        reason_code="UNCERTAIN_PROVIDER_EFFECT",
                    )
            return WorkResult(
                "RECOVERED",
                session_id,
                root=session.batch_root,
                reason_code=None if work else "NO_WORK",
            )


__all__ = ["RecoverSession"]
