"""PostgreSQL source adapter boundary."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from data_platform.layer1.application.ports.credentials import ResolvedPostgresqlCredential
from data_platform.layer1.domain.metadata import TechnicalAssetObservation
from data_platform.layer1.domain.scope import DiscoveryScope
from data_platform.layer1.domain.source import SourceConfiguration


@dataclass(frozen=True, slots=True)
class ConnectionTestObservation:
    database_name: str
    server_version: str | None
    tested_at: datetime


class PostgresqlConnector(Protocol):
    def test_connection(
        self,
        configuration: SourceConfiguration,
        credential: ResolvedPostgresqlCredential,
        scope: DiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> ConnectionTestObservation: ...

    def collect_metadata(
        self,
        configuration: SourceConfiguration,
        credential: ResolvedPostgresqlCredential,
        scope: DiscoveryScope,
        *,
        deadline_at: datetime,
    ) -> Sequence[TechnicalAssetObservation]: ...
