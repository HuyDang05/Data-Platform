"""Layer 5 projection of the thesis M08 workflow (readiness, start, decisions)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import UUID

import pytest

from data_platform.layer5_management.m01_management_gateway.common.application import (
    GatewayUnavailable,
)
from data_platform.layer5_management.m01_management_gateway.pipeline.quality_view import (
    QualityReviewViews,
    _unpublished_decisions,
)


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


def test_record_runs_are_ready_once_their_m05_m06_steps_succeeded() -> None:
    nodes = {
        "m:read": _node("m:read", "L2-M02", "ALWAYS"),
        "m:entities": _node("m:entities", "L2-M05"),
        "m:semantics": _node("m:semantics", "L2-M06"),
        "m:embedding": _node("m:embedding", "L2-M07", "DISABLED"),
    }

    def entry(m06_state: str) -> dict[str, Any]:
        return {
            "run": SimpleNamespace(run_id=UUID(int=3), root_run_id=UUID(int=4), state="SUCCEEDED"),
            "item": {"source_display_name": "NoSQL-MongoDB"},
            "policy_id": "thesis-m01-m06-v1",
            "nodes": nodes,
            "m05": [SimpleNamespace(node_key="m:entities", state="SUCCEEDED")],
            "m06": [SimpleNamespace(node_key="m:semantics", state=m06_state)],
            "m07": [SimpleNamespace(node_key="m:embedding", state="SKIPPED")],
            "m08": [],
        }

    ready, waiting = _Views([entry("SUCCEEDED"), entry("PENDING")]).quality_review_readiness("org")[
        "items"
    ]
    assert ready["ready"] is True and ready["start_mode"] == "EXTEND_RUN"
    assert ready["unit_kind"] == "RECORDS" and ready["record_collections"] == 1
    assert ready["documents"] == 0
    assert ready["inputs"] == {
        "M05": {"total": 1, "succeeded": 1},
        "M06": {"total": 1, "succeeded": 1},
    }
    assert waiting["ready"] is False and waiting["blocking_reason"] == "UPSTREAM_INCOMPLETE"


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


def test_review_detail_shows_value_provenance_and_evidence_text() -> None:
    views = _Views([])
    requirement = {
        "requirement_id": "art-1",
        "artifact_id": "art-1",
        "artifact_kind": "SEMANTIC_METADATA",
        "semantic_key": "document.summary",
        "decision_score_bp": 8750,
        "reason_codes": ["MODEL_ONLY_REQUIRES_REVIEW"],
        "asset_id": "a",
        "batch_run_id": str(UUID(int=7)),
        "evidence": [
            {"owner": "L2-M04", "kind": "NORMALIZED_DOCUMENT_ELEMENT", "object_id": "e3"},
            {"owner": "L2-M04", "kind": "NORMALIZED_OUTPUT", "object_id": "o1"},
        ],
        "state": "OPEN",
        "version": 1,
    }
    views._quality.queries.requirement = lambda org, rid: requirement if rid == "art-1" else None
    artifact = {
        "artifact": {
            "payload": {"payload_checksum": "p1"},
            "metadata_type": "DOCUMENT_SUMMARY",
            "evidence": [{"evidence": {"object_id": "e3"}, "support_role": "PRIMARY"}],
        }
    }
    payload = {
        "value": {
            "value": "Biên bản đối soát COD tháng 3",
            "processors": ["MODEL"],
            "model_quote": "đối soát COD",
        }
    }

    class _Store:
        def get_many(self, collection: str, org: str, ids: tuple[str, ...]) -> dict[str, Any]:
            return {"art-1": artifact} if collection == "artifacts" else {"p1": payload}

    class _Uow:
        store = _Store()

        def __enter__(self) -> _Uow:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    views._semantic_runtime = SimpleNamespace(uow_factory=_Uow)  # type: ignore[attr-defined]
    views._document_elements = lambda org, asset, run_id: {  # type: ignore[method-assign]
        "e3": {"text": "Biên bản xử lý chênh lệch COD", "reading_order": 3, "output_id": "o1"}
    }

    detail = views.quality_review_detail("org", "art-1")

    assert detail["value"] == "Biên bản đối soát COD tháng 3"
    assert detail["processors"] == ["MODEL"] and detail["display_name"] == "a.pdf"
    assert detail["value_details"] == {"model_quote": "đối soát COD"}
    assert detail["details"] == {"metadata_type": "DOCUMENT_SUMMARY"}
    element, whole = detail["evidence"]
    assert element["text"] == "Biên bản xử lý chênh lệch COD" and element["reading_order"] == 3
    assert element["support_role"] == "PRIMARY"
    assert whole["text"].startswith("Toàn bộ văn bản")
    with pytest.raises(GatewayUnavailable) as missing:
        views.quality_review_detail("org", "missing")
    assert missing.value.code == "L2-M08-REQUIREMENT-NOT-FOUND"


def _decided(
    root: str, at: str, action: str = "APPROVE", effect: str = "APPLIED"
) -> dict[str, Any]:
    return {"root_run_id": root, "decided_at": at, "action": action, "effect_state": effect}


def test_unpublished_decisions_are_those_made_after_the_last_evaluation_started() -> None:
    queries = SimpleNamespace(
        reports=lambda org: [
            {"root_run_id": "a", "run_id": "r2", "evaluated_at": "2026-11-30T10:10:00+00:00"},
            {"root_run_id": "a", "run_id": "r1", "evaluated_at": "2026-11-30T08:00:00+00:00"},
        ],
        progress=lambda org, run_id: {
            "state": "SUCCEEDED",
            "started_at": "2026-11-30T10:00:00+00:00",
        },
    )
    rows = [
        _decided("a", "2026-11-30T09:00:00+00:00"),  # read by the run: published
        _decided("a", "2026-11-30T10:05:00+00:00"),  # made while it was running
        _decided("a", "2026-11-30T11:00:00+00:00", "REJECT"),
        _decided("a", "2026-11-30T11:01:00+00:00", effect="PENDING"),
        _decided("a", "2026-11-30T11:02:00+00:00", effect="FAILED"),
        {"root_run_id": "a", "action": None},
    ]
    assert _unpublished_decisions(queries, "org", rows) == [
        {"root_run_id": "a", "approved": 1, "rejected": 1, "applying": 1, "failed": 1}
    ]
    assert _unpublished_decisions(queries, "org", rows[:1]) == []
