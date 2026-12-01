from datetime import UTC, datetime
from uuid import UUID, uuid4

from data_platform.layer1_integration.m03_validation_discovery.application.durable_workflow import (
    DurableRunCoordinator,
)
from data_platform.layer1_integration.m03_validation_discovery.domain.runs import RunAggregate
from data_platform.layer1_integration.m03_validation_discovery.domain.values import (
    AdapterSnapshot,
    ExecutionBudget,
    RunSnapshot,
    RunState,
)


class Store:
    def __init__(self) -> None:
        self.runs: dict[tuple[str, UUID], RunAggregate] = {}
        self.keys: dict[tuple[str, str], UUID] = {}

    def create(self, kind: str, run: RunAggregate, key: str) -> UUID:
        existing = self.keys.get((kind, key))
        if existing is not None:
            return existing
        self.runs[kind, run.run_id] = run
        self.keys[kind, key] = run.run_id
        return run.run_id

    def get(self, kind: str, run_id: UUID) -> RunAggregate | None:
        return self.runs.get((kind, run_id))

    def save(self, kind: str, run: RunAggregate) -> None:
        self.runs[kind, run.run_id] = run


class Dispatcher:
    def __init__(self) -> None:
        self.calls: list[tuple[str, UUID]] = []

    def dispatch(self, kind: str, run_id: UUID) -> None:
        self.calls.append((kind, run_id))


def _snapshot(now: datetime) -> RunSnapshot:
    return RunSnapshot(
        "org-one",
        uuid4(),
        uuid4(),
        "a" * 64,
        AdapterSnapshot("fixture", "1.0.0", "b" * 64),
        "test-v1",
        ExecutionBudget(),
        now,
    )


def test_persist_before_dispatch_replay_and_worker_redelivery() -> None:
    now, store, dispatcher = datetime.now(UTC), Store(), Dispatcher()
    coordinator = DurableRunCoordinator(store, dispatcher)
    run_id = uuid4()
    assert coordinator.request("validation", _snapshot(now), run_id, "same") == run_id
    assert store.get("validation", run_id) is not None
    assert coordinator.request("validation", _snapshot(now), uuid4(), "same") == run_id

    def succeed(run: RunAggregate) -> RunAggregate:
        return run.finish(RunState.SUCCEEDED, now=now)

    first = coordinator.execute(
        "validation", run_id, worker_id="worker-1", now=now, handler=succeed
    )
    replay = coordinator.execute(
        "validation", run_id, worker_id="worker-2", now=now, handler=succeed
    )
    assert first.state is RunState.SUCCEEDED
    assert replay == first
