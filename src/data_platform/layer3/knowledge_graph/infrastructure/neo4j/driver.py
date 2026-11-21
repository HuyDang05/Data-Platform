"""Shared Neo4j driver lifecycle with bounded sessions and retry time."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from neo4j import Driver as Neo4jDriver
from neo4j import GraphDatabase

T = TypeVar("T")


class Neo4jRuntime:
    def __init__(
        self,
        *,
        uri: str,
        username: str,
        password: str,
        database: str = "neo4j",
        connection_timeout_seconds: float = 10.0,
        max_retry_seconds: float = 15.0,
        max_connection_pool_size: int = 10,
    ) -> None:
        self.database = database
        self._connect: Callable[[], Neo4jDriver] = lambda: GraphDatabase.driver(
            uri,
            auth=(username, password),
            connection_timeout=connection_timeout_seconds,
            max_transaction_retry_time=max_retry_seconds,
            max_connection_pool_size=max_connection_pool_size,
        )
        self._driver: Neo4jDriver = self._connect()

    @property
    def driver(self) -> Neo4jDriver:
        return self._driver

    def reset_after_fork(self) -> None:
        """Give a forked worker its own pool; the parent's sockets are never touched here."""
        self._driver = self._connect()

    def verify_connectivity(self) -> None:
        self._driver.verify_connectivity()

    def execute_read(self, callback: Callable[..., T], **kwargs: Any) -> T:
        with self._driver.session(database=self.database) as session:
            return session.execute_read(callback, **kwargs)

    def execute_write(self, callback: Callable[..., T], **kwargs: Any) -> T:
        with self._driver.session(database=self.database) as session:
            return session.execute_write(callback, **kwargs)

    def close(self) -> None:
        self._driver.close()

    def __enter__(self) -> Neo4jRuntime:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()


__all__ = ["Neo4jRuntime"]
