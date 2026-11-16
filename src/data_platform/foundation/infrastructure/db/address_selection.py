"""Route new database connections to a reachable address of a multi-address host.

Managed poolers (for example Supavisor behind ``*.pooler.supabase.com``) publish
several A records.  When some of them are unreachable from the client network,
libpq tries them in DNS order and waits a full ``connect_timeout`` on every dead
address: process startup took ~28 seconds and connections failed outright when
the reachable address was also slow.  The selector probes all addresses with a
short TCP connect in parallel, remembers the first that answers and pins it via
``hostaddr`` (``host`` is kept for TLS/SNI).  A failed connection invalidates
the choice so the next connection re-probes.
"""

from __future__ import annotations

import ipaddress
import socket
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine

PROBE_TIMEOUT_SECONDS = 3.0
SELECTION_TTL_SECONDS = 300.0

Resolver = Callable[[str, int], Sequence[str]]
Prober = Callable[[str, int, float], None]


def _resolve(host: str, port: int) -> Sequence[str]:
    addresses: list[str] = []
    for family, _type, _proto, _name, sockaddr in socket.getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    ):
        if family in {socket.AF_INET, socket.AF_INET6}:
            address = str(sockaddr[0])
            if address not in addresses:
                addresses.append(address)
    return addresses


def _probe(address: str, port: int, timeout: float) -> None:
    with socket.create_connection((address, port), timeout=timeout):
        return


class ReachableAddressSelector:
    """Thread-safe, cached choice of the first reachable address of ``host``."""

    def __init__(
        self,
        host: str,
        port: int,
        *,
        resolver: Resolver = _resolve,
        prober: Prober = _probe,
        clock: Callable[[], float] = time.monotonic,
        probe_timeout: float = PROBE_TIMEOUT_SECONDS,
        ttl: float = SELECTION_TTL_SECONDS,
    ) -> None:
        self._host = host
        self._port = port
        self._resolver = resolver
        self._prober = prober
        self._clock = clock
        self._probe_timeout = probe_timeout
        self._ttl = ttl
        self._lock = threading.Lock()
        self._selected: str | None = None
        self._selected_at = 0.0

    def select(self) -> str | None:
        """Return a pinned address, or ``None`` to let libpq resolve normally."""
        with self._lock:
            if self._selected is not None and self._clock() - self._selected_at < self._ttl:
                return self._selected
            try:
                addresses = list(self._resolver(self._host, self._port))
            except OSError:
                return None
            if len(addresses) <= 1:
                return None
            chosen = self._first_reachable(addresses)
            self._selected = chosen
            self._selected_at = self._clock()
            return chosen

    def invalidate(self) -> None:
        with self._lock:
            self._selected = None

    def _first_reachable(self, addresses: Sequence[str]) -> str | None:
        executor = ThreadPoolExecutor(max_workers=len(addresses))
        try:
            pending: dict[Future[None], str] = {
                executor.submit(self._prober, address, self._port, self._probe_timeout): address
                for address in addresses
            }
            while pending:
                done, _ = wait(pending, return_when=FIRST_COMPLETED)
                for future in done:
                    address = pending.pop(future)
                    if future.exception() is None:
                        return address
            return None
        finally:
            executor.shutdown(wait=False, cancel_futures=True)


def _is_literal_or_local(host: str) -> bool:
    if host in {"localhost", ""} or "/" in host:
        return True
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return False
    return True


def install_reachable_address_routing(
    engine: Engine, host: str | None, port: int | None
) -> ReachableAddressSelector | None:
    """Pin new connections of ``engine`` to a reachable address of ``host``."""
    if not host or port is None or _is_literal_or_local(host):
        return None
    selector = ReachableAddressSelector(host, port)

    @event.listens_for(engine, "do_connect")
    def _route(dialect: Any, _record: Any, cargs: list[Any], cparams: dict[str, Any]) -> Any:
        address = selector.select()
        if address is not None and "hostaddr" not in cparams:
            cparams = {**cparams, "hostaddr": address}
        try:
            return dialect.connect(*cargs, **cparams)
        except Exception:
            selector.invalidate()
            raise

    return selector


__all__ = [
    "PROBE_TIMEOUT_SECONDS",
    "SELECTION_TTL_SECONDS",
    "ReachableAddressSelector",
    "install_reachable_address_routing",
]
