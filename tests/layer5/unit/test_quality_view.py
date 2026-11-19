"""Layer 5 projection of the thesis M08 workflow (readiness, start, decisions)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from data_platform.layer5.management_gateway.application import GatewayUnavailable
from data_platform.layer5.management_gateway.quality_view import QualityReviewViews


def _node(key: str, module: str, mode: str = "MANUAL") -> Any:
    return SimpleNamespace(
        node_key=key, asset_id=key.split(":")[0], target_module=module, activation_mode=mode
    )


def _entry(run_state: str, *, quality: bool, m08_state: str | None = None) -> dict[str, Any]:
    nodes = {
        "a:read": _node("a:read", "L2-M03", "ALWAYS"),
        "a:embedding": _node("a:embedding", "L2-M07"),
    }
    if quality:
        nodes["run:quality"] = _node("run:quality", "L2-M08")
    return {
        "run": SimpleNamespace(run_id=UUID(int=1), root_run_id=UUID(int=2), state=run_state),
        "item": {"source_display_name": "File-Unstructured"},
        "policy_id": "thesis-m01-m07-v1",
        "nodes": nodes,
        "m07": [SimpleNamespace(node_key="a:embedding", state="SUCCEEDED")],
        "m08": []
        if m08_state is None
        else [SimpleNamespace(node_key="run:quality", state=m08_state, terminal_reason_code=None)],
    }


class _Reviews:
    def decide(self, organization_id: str, requirement_id: str, **kwargs: Any) -> dict[str, Any]:
        if requirement_id == "missing":
            raise KeyError(requirement_id)
        if kwargs["action"] == "EDIT":
            raise ValueError("L2-M08-ACTION-NOT-SUPPORTED")
        return {"requirement_id": requirement_id, "effect_state": "APPLIED", **kwargs}


class _Views(QualityReviewViews):
    def __init__(self, entries: list[dict[str, Any]], *, with_start: bool = True) -> None:
        self.entries = entries
        self.started: list[tuple[str, tuple[UUID, ...]]] = []
        self.dispatched: list[UUID] = []
        self._dispatch_run = lambda org, run_id: self.dispatched.append(run_id)
        self._quality = SimpleNamespace(
            bundle_id="thesis-m08-rules-v1",
            bundle_checksum="c" * 64,
            rules=({"rule_id": "QR-001"},),
            queries=SimpleNamespace(
                evaluations_for_run=lambda org, run_id: [{"report_id": "r1", "gate": "PASS"}]
            ),
            reviews=_Reviews(),
        )

        def start(org: str, run_ids: tuple[UUID, ...]) -> Any:
            self.started.append((org, run_ids))
            return SimpleNamespace(
                cohort_id="x",
                run_ids=(UUID(int=9),),
                extended=(),
                dispatched_steps=1,
                outcome="STARTED",
            )

        self._workflow = SimpleNamespace(start_quality_review=start if with_start else None)

    def _m06_runs(self, organization_id: str) -> list[dict[str, Any]]:
        return self.entries

    def _m07_asset_names(self, organization_id: str) -> dict[str, str]:
        return {"a": "a.pdf"}


def test_readiness_modes_follow_the_run_shape() -> None:
    views = _Views(
        [
            _entry("SUCCEEDED", quality=False),
            _entry("RUNNING", quality=True, m08_state="PENDING"),
            _entry("SUCCEEDED", quality=True, m08_state="SUCCEEDED"),
            _entry("RUNNING", quality=True, m08_state="RUNNING"),
        ]
    )
    result = views.quality_review_readiness("org")
    assert result["available"] is True
    assert [item["start_mode"] for item in result["items"]] == [
        "EXTEND_RUN",
        "OPEN_GATE",
        "RERUN_M08",
        "OPEN_GATE",
    ]
    assert result["items"][3]["blocking_reason"] == "QUALITY_STARTED"
    assert result["items"][2]["evaluation"] == {"report_id": "r1", "gate": "PASS"}


def test_start_dispatches_the_extended_runs() -> None:
    views = _Views([])
    outcome = views.start_quality_review("org", (str(UUID(int=1)),))
    assert outcome["dispatched_steps"] == 1 and views.dispatched == [UUID(int=9)]
    with pytest.raises(GatewayUnavailable) as invalid:
        views.start_quality_review("org", ("not-a-uuid",))
    assert invalid.value.code == "L2-M08-INVALID-RUN-ID"


def test_decisions_map_errors_to_gateway_codes() -> None:
    views = _Views([])
    ok = views.decide_quality_review("org", "art-1", action="APPROVE", reason="ok!", actor_id="me")
    assert ok["effect_state"] == "APPLIED"
    with pytest.raises(GatewayUnavailable) as missing:
        views.decide_quality_review("org", "missing", action="APPROVE", reason="ok!", actor_id="me")
    assert missing.value.code == "L2-M08-REQUIREMENT-NOT-FOUND"
    with pytest.raises(GatewayUnavailable) as edit:
        views.decide_quality_review("org", "art-1", action="EDIT", reason="ok!", actor_id="me")
    assert edit.value.code == "L2-M08-ACTION-NOT-SUPPORTED"
