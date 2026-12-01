from typing import Protocol

from data_platform.layer2_processing.m05_entity_resolution.domain import Metrics


class GoldFixturePort(Protocol):
    def pairs(self, fixture_checksum: str) -> tuple[set[tuple[str, str]], set[tuple[str, str]]]: ...
    def save_report(self, organization_id: str, report: Metrics) -> None: ...
