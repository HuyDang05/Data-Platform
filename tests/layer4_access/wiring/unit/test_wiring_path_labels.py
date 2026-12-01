"""Graph path endpoints get display codes from the curated records behind each entity."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

from data_platform.layer4_access.wiring.labels import (
    EntityLabeler,
    code_of,
    label_paths,
    path_endpoints,
)


def _field(value: str, state: str = "VALID") -> Any:
    return SimpleNamespace(state=state, value=SimpleNamespace(value=value))


def _record(fields: dict[str, Any]) -> Any:
    return SimpleNamespace(body=SimpleNamespace(item_type="CURATED_RECORD", fields=fields))


def _path(scope: str, source: tuple[str, str], target: tuple[str, str]) -> dict[str, Any]:
    return {
        "result_type": "PATH",
        "scope_key": scope,
        "payload": {
            "relation_type": "PLACED",
            "source": {"stable_id": source[0], "entity_type": source[1]},
            "target": {"stable_id": target[0], "entity_type": target[1]},
        },
    }


def test_code_is_the_first_valid_identifying_field() -> None:
    items = [
        SimpleNamespace(body=SimpleNamespace(item_type="CANONICAL_ENTITY")),
        _record({"/order_id": _field("x", state="REDACTED")}),
        _record({"/order_id": _field(" QH-ORD-0006657 ")}),
    ]
    assert code_of(items, "/order_id") == "QH-ORD-0006657"
    assert code_of(items, "/ticket_id") is None


def test_endpoints_are_labelled_in_place_and_unknown_ones_keep_their_id() -> None:
    results = [
        _path("s1", ("ent_c", "CUSTOMER"), ("ent_o", "ORDER")),
        {"result_type": "FACT", "payload": {}},
    ]
    assert path_endpoints(results) == [("s1", "ent_c", "CUSTOMER"), ("s1", "ent_o", "ORDER")]
    label_paths(results, {"ent_o": "QH-ORD-1"})
    payload = results[0]["payload"]
    assert payload["target"]["label"] == "QH-ORD-1"
    assert "label" not in payload["source"]


class _Read:
    def __init__(self, fail: bool = False) -> None:
        self.calls: list[str] = []
        self.fail = fail

    def read(self, request: Any) -> Any:
        self.calls.append(request.query.entity_id)
        if self.fail:
            raise RuntimeError("store down")
        code = {"ent_o": ("/order_id", "QH-ORD-1"), "ent_c": ("/customer_code", "QH-CUST-1")}
        path, value = code[request.query.entity_id]
        return SimpleNamespace(status="OK", items=[_record({path: _field(value)})])


def _grant(curated: tuple[str, ...] = ("curated-reader",)) -> Any:
    binding = SimpleNamespace(
        manifest_id="m1",
        manifest_version=1,
        manifest_checksum="a" * 64,
        receipt_id="r1",
        receipt_checksum="b" * 64,
        store_projection_versions={"L3-M01": 1},
    )
    return SimpleNamespace(
        store_roles=SimpleNamespace(curated=curated, pii=False),
        bindings={"s1": binding},
        context=SimpleNamespace(
            organization_id="org", principal_id="p", policy_id="pol", policy_revision=2
        ),
        correlation_id="c-1",
        store_purpose="ANALYTICS_READ",
        policy_checksum="c" * 64,
    )


def test_labeler_reads_one_code_per_entity_under_the_request_binding() -> None:
    read = _Read()
    labels = asyncio.run(
        EntityLabeler(read).labels(
            _grant(),
            [
                ("s1", "ent_c", "CUSTOMER"),
                ("s1", "ent_o", "ORDER"),
                ("s1", "ent_o", "ORDER"),  # the same endpoint twice is read once
                ("s9", "ent_x", "ORDER"),  # a scope without binding is skipped
                ("s1", "ent_d", "DOCUMENT_MENTION"),  # no business code
            ],
        )
    )
    assert labels == {"ent_c": "QH-CUST-1", "ent_o": "QH-ORD-1"}
    assert sorted(read.calls) == ["ent_c", "ent_o"]


def test_labeler_never_fails_the_answer() -> None:
    assert (
        asyncio.run(EntityLabeler(_Read(fail=True)).labels(_grant(), [("s1", "ent_o", "ORDER")]))
        == {}
    )
    assert (
        asyncio.run(EntityLabeler(_Read()).labels(_grant(curated=()), [("s1", "ent_o", "ORDER")]))
        == {}
    )
