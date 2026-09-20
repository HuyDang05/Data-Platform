"""Same Idempotency-Key plus fingerprint yields one CLASSIFY_ASSET run."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Lock
from uuid import uuid4

import pytest

from data_platform.layer1.application.use_cases.start_classification import StartClassification
from data_platform.layer1.contracts.v5.classification import (
    ClassificationRunAccepted,
    StartClassificationRequest,
)
from data_platform.layer1.domain.classification import ClassificationMode
from data_platform.shared.kernel.clock import FixedClock
from integration.layer1.test_f005_rule_only import (
    NOW,
    SOURCE_ID,
    _asset,
    _context,
    _Publisher,
    _Repo,
    _Source,
    _Unit,
    _version,
)


class _LockedRepo(_Repo):
    def __init__(self, unit: _Unit) -> None:
        super().__init__(unit)
        self._lock = Lock()

    @contextmanager
    def transaction(self) -> Iterator[_Unit]:
        with self._lock:
            yield self.unit


@pytest.mark.integration
def test_same_idempotency_key_reuses_one_classification_run() -> None:
    asset_id = uuid4()
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email", "phone"))},
        _Source(SOURCE_ID),
    )
    publisher = _Publisher()
    start = StartClassification(_Repo(unit), publisher, FixedClock(NOW))
    body = StartClassificationRequest(
        asset_version=1, classification_mode=ClassificationMode.RULE_ONLY
    )
    first = start.execute(
        asset_id, body, idempotency_key="f005-classify-idem-0001", context=_context()
    )
    second = start.execute(
        asset_id, body, idempotency_key="f005-classify-idem-0001", context=_context()
    )
    assert first.reused is False
    assert second.reused is True
    assert first.run_id == second.run_id
    assert len(publisher.publications) == 1
    assert len(unit.classifications) == 1


@pytest.mark.integration
def test_concurrent_same_key_shares_one_effective_run() -> None:
    asset_id = uuid4()
    unit = _Unit(
        {asset_id: _asset(asset_id)},
        {(asset_id, 1): _version(asset_id, ("email",))},
        _Source(SOURCE_ID),
    )
    publisher = _Publisher()
    start = StartClassification(_LockedRepo(unit), publisher, FixedClock(NOW))
    body = StartClassificationRequest(
        asset_version=1, classification_mode=ClassificationMode.RULE_ONLY
    )

    def _start(_: int) -> ClassificationRunAccepted:
        return start.execute(
            asset_id, body, idempotency_key="f005-classify-race-0001", context=_context()
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = tuple(pool.map(_start, range(4)))

    run_ids = {item.run_id for item in results}
    assert len(run_ids) == 1
    assert sum(item.reused is False for item in results) == 1
    assert len(publisher.publications) == 1
    assert len(unit.classifications) == 1
