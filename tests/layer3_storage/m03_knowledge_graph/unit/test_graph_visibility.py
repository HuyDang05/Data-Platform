"""M03 visibility for the M04 head publisher: adapter + Neo4j CAS control flow (fake tx)."""

from datetime import UTC, datetime
from typing import Any

import pytest

from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.adapters.m04_visibility import (
    GraphStoreVisibility,
)
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j import queries
from data_platform.layer3_storage.m03_knowledge_graph.infrastructure.neo4j.repositories import (
    InMemoryGraphRepository,
    Neo4jGraphRepository,
)
from data_platform.layer3_storage.m03_knowledge_graph.public.v1.visibility import (
    GraphVisibilityCommandV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1 import StoreVisibilityRequestV1

pytestmark = pytest.mark.unit
H = "a" * 64


def _request(action: str = "ACTIVATE", **values: Any) -> StoreVisibilityRequestV1:
    base: dict[str, Any] = {
        "action": action,
        "command_id": f"cmd-{action}-{values.get('manifest_version', 1)}",
        "command_checksum": "b" * 64,
        "organization_id": "org-a",
        "correlation_id": "c",
        "scope_key": "scope-a",
        "manifest_id": "m1",
        "manifest_version": 1,
        "manifest_checksum": H,
        "receipt_id": "r1",
        "receipt_checksum": "c" * 64,
        "expected_previous_manifest_version": None,
        "expected_projection_version": 0,
        "issued_at": datetime(2026, 11, 21, tzinfo=UTC),
    }
    base.update(values)
    return StoreVisibilityRequestV1(**base)


def test_adapter_reads_and_moves_the_graph_projection() -> None:
    store = GraphStoreVisibility(InMemoryGraphRepository())
    before = store.current("org-a", "scope-a")
    assert (before.manifest_id, before.projection_version) == (None, 0)
    assert store.apply(_request()).status == "APPLIED"
    after = store.current("org-a", "scope-a")
    assert (after.manifest_id, after.manifest_version, after.projection_version) == ("m1", 1, 1)
    assert store.apply(_request()).status == "UNCHANGED"  # same command id = replay
    stale = store.apply(_request(manifest_version=2, command_id="cmd-2"))
    assert (stale.status, stale.retryable) == ("FAILED", True)
    assert stale.safe_error_code == "L3-M03-STALE_PROJECTION"


class Tx:
    """Answers each fixed Cypher family from scripted state, recording what ran."""

    def __init__(self, *, projection: dict[str, Any] | None, manifest_found: int = 1) -> None:
        self.projection = projection
        self.manifest_found = manifest_found
        self.command: dict[str, Any] | None = None
        self.ran: list[str] = []
        self.deferred: list[dict[str, Any]] = []
        self.receipt: dict[str, Any] = {}
        self.resolve_params: dict[str, Any] = {}

    def run(self, query: str, **params: Any) -> Any:
        name = next(key for key in dir(queries) if getattr(queries, key) is query)
        self.ran.append(name)
        record: Any = None
        if name == "READ_VISIBILITY_COMMAND":
            record = self.command
        elif name == "READ_PROJECTION":
            record = self.projection
        elif name == "MANIFEST_MATERIALIZED":
            record = {"found": self.manifest_found}
        elif name == "ADVANCE_PROJECTION":
            version = 0 if self.projection is None else self.projection["version"]
            record = (
                {"version": version + 1}
                if version == params["expected_projection_version"]
                else None
            )
        elif name in {"RETIRE_CURRENT_MEMBERSHIPS", "ACTIVATE_MEMBERSHIPS", "REVOKE_MEMBERSHIPS"}:
            record = {"changed": 3}
        elif name == "WRITE_VISIBILITY_COMMAND":
            self.receipt = params
            record = {"projection_version": params["projection_version"]}
        elif name == "RESOLVE_DEFERRED":
            self.resolve_params = params
            record = {"resolved": 2}
        elif name == "DEFERRED_OUTCOMES":
            return _Result(None, rows=self.deferred)
        return _Result(record)


class _Result:
    def __init__(self, record: Any, rows: list[dict[str, Any]] | None = None) -> None:
        self._record = record
        self._rows = rows or []

    def __iter__(self) -> Any:
        return iter(self._rows)

    def consume(self) -> None:
        return None

    def single(self, strict: bool = False) -> Any:
        if strict and self._record is None:
            raise AssertionError("strict single() on an empty result")
        return self._record


def _command(action: str = "ACTIVATE", **values: Any) -> GraphVisibilityCommandV1:
    base: dict[str, Any] = {
        "organization_id": "org-a",
        "command_id": "cmd-1",
        "command_checksum": "b" * 64,
        "action": action,
        "scope_key": "scope-a",
        "manifest_id": "m2",
        "manifest_version": 2,
        "manifest_checksum": H,
        "completed_receipt_id": "r2",
        "completed_receipt_checksum": "c" * 64,
        "expected_previous_manifest_version": 1,
        "expected_projection_version": 4,
    }
    base.update(values)
    return GraphVisibilityCommandV1(**base)


def _apply(tx: Tx, command: GraphVisibilityCommandV1) -> Any:
    return Neo4jGraphRepository._apply_visibility(tx, command=command)  # type: ignore[arg-type]


def test_neo4j_activation_is_a_projection_cas_with_membership_swap() -> None:
    tx = Tx(projection={"version": 4, "manifest_version": 1})
    result = _apply(tx, _command())
    assert (result.status, result.projection_version, result.changed_membership_count) == (
        "APPLIED",
        5,
        6,
    )
    assert tx.ran[-6:] == [
        "ADVANCE_PROJECTION",
        "RESOLVE_DEFERRED",  # cross-batch relations resolve before the membership swap
        "DEFERRED_OUTCOMES",
        "RETIRE_CURRENT_MEMBERSHIPS",
        "ACTIVATE_MEMBERSHIPS",
        "WRITE_VISIBILITY_COMMAND",
    ]
    revoke = Tx(projection={"version": 5, "manifest_version": 2})
    revoked = _apply(
        revoke,
        _command("REVOKE", expected_previous_manifest_version=2, expected_projection_version=5),
    )
    assert revoked.status == "APPLIED" and "REVOKE_MEMBERSHIPS" in revoke.ran


@pytest.mark.parametrize(
    ("tx", "command", "status", "code"),
    [
        (Tx(projection={"version": 3, "manifest_version": 1}), _command(), "STALE",
         "STALE_PROJECTION"),
        (Tx(projection={"version": 4, "manifest_version": 3}),
         _command(expected_previous_manifest_version=3), "STALE", "MANIFEST_REGRESSION"),
        (Tx(projection={"version": 4, "manifest_version": 1}, manifest_found=0), _command(),
         "REJECTED", "MANIFEST_NOT_MATERIALIZED"),
    ],
)  # fmt: skip
def test_neo4j_visibility_fails_closed(
    tx: Tx, command: GraphVisibilityCommandV1, status: str, code: str
) -> None:
    result = _apply(tx, command)
    assert (result.status, result.error.code) == (status, code)
    assert "ADVANCE_PROJECTION" not in tx.ran  # nothing is written on a rejected command


def test_neo4j_replayed_command_is_unchanged_or_rejected_on_checksum_drift() -> None:
    tx = Tx(projection={"version": 5, "manifest_version": 2})
    tx.command = {"command_checksum": "b" * 64, "projection_version": 5,
                  "changed_membership_count": 6}  # fmt: skip
    assert _apply(tx, _command()).status == "UNCHANGED"
    drift = _apply(tx, _command(command_checksum="f" * 64))
    assert (drift.status, drift.error.code) == ("REJECTED", "COMMAND_CHECKSUM_CONFLICT")


def test_activation_records_resolved_and_skipped_cross_batch_relations() -> None:
    tx = Tx(projection={"version": 4, "manifest_version": 1})
    tx.deferred = [
        {"state": "RESOLVED", "count": 7},
        {"state": "SKIPPED_OUTSIDE_MANIFEST", "count": 2},
        {"state": "SKIPPED_ENDPOINT_TYPE", "count": 1},
    ]
    assert _apply(tx, _command()).status == "APPLIED"
    assert (
        tx.receipt["deferred_resolved"],
        tx.receipt["deferred_skipped_outside_manifest"],
        tx.receipt["deferred_skipped_endpoint_type"],
    ) == (7, 2, 1)
    allowed = {
        (a["relation_type"], a["source_type"], a["target_type"])
        for a in tx.resolve_params["allowed"]
    }
    assert ("PLACED", "CUSTOMER", "ORDER") in allowed  # the same allowlist as same-batch pages
    assert ("MENTIONS", "DOCUMENT_MENTION", "ORDER") not in allowed
