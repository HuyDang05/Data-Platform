from __future__ import annotations

import time
from collections.abc import Callable

import pytest
from sqlalchemy import create_engine

from data_platform.foundation.infrastructure.db.address_selection import (
    ReachableAddressSelector,
    install_reachable_address_routing,
)


def _prober(
    reachable: set[str], delays: dict[str, float] | None = None
) -> tuple[Callable[[str, int, float], None], list[str]]:
    calls: list[str] = []

    def probe(address: str, _port: int, _timeout: float) -> None:
        calls.append(address)
        time.sleep((delays or {}).get(address, 0.0))
        if address not in reachable:
            raise TimeoutError(address)

    return probe, calls


@pytest.mark.unit
def test_selects_the_reachable_address_when_others_are_blackholed() -> None:
    probe, calls = _prober({"10.0.0.3"}, {"10.0.0.1": 0.2, "10.0.0.2": 0.2})
    selector = ReachableAddressSelector(
        "pooler.example.com",
        6543,
        resolver=lambda _h, _p: ["10.0.0.1", "10.0.0.2", "10.0.0.3"],
        prober=probe,
    )

    assert selector.select() == "10.0.0.3"
    assert set(calls) == {"10.0.0.1", "10.0.0.2", "10.0.0.3"}


@pytest.mark.unit
def test_selection_is_cached_until_invalidated() -> None:
    probe, calls = _prober({"10.0.0.1", "10.0.0.2"})
    now = [0.0]
    selector = ReachableAddressSelector(
        "pooler.example.com",
        6543,
        resolver=lambda _h, _p: ["10.0.0.1", "10.0.0.2"],
        prober=probe,
        clock=lambda: now[0],
        ttl=300,
    )

    first = selector.select()
    probes_after_first = len(calls)
    now[0] = 100.0
    assert selector.select() == first
    assert len(calls) == probes_after_first
    selector.invalidate()
    assert selector.select() in {"10.0.0.1", "10.0.0.2"}
    assert len(calls) > probes_after_first


@pytest.mark.unit
def test_single_address_or_unreachable_hosts_fall_back_to_libpq() -> None:
    single = ReachableAddressSelector(
        "db.example.com", 5432, resolver=lambda _h, _p: ["10.0.0.9"], prober=_prober(set())[0]
    )
    none_reachable = ReachableAddressSelector(
        "db.example.com",
        5432,
        resolver=lambda _h, _p: ["10.0.0.1", "10.0.0.2"],
        prober=_prober(set())[0],
    )

    assert single.select() is None
    assert none_reachable.select() is None


@pytest.mark.unit
def test_literal_and_local_hosts_are_not_rerouted() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:")

    assert install_reachable_address_routing(engine, "127.0.0.1", 5432) is None
    assert install_reachable_address_routing(engine, "localhost", 5432) is None
    assert install_reachable_address_routing(engine, None, None) is None
    assert install_reachable_address_routing(engine, "pooler.example.com", 6543) is not None
