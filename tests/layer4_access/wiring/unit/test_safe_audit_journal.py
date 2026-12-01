"""The Layer 4 access audit survives a restart through an append-only journal of safe fields.

Regression: the audit ring behind the Layer 5 audit explorer lived only in memory and was lost on
every API restart.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from data_platform.layer4_access.wiring.runtime import SafeLogAudit


class _Event:
    """Stands in for KnowledgeAccessAuditMetadataV1 (pydantic ``include`` semantics)."""

    def __init__(self, number: int, organization_id: str = "org-a") -> None:
        self.values: dict[str, Any] = {
            "event_id": f"event-{number}",
            "organization_id": organization_id,
            "principal_id": "agent-1",
            "outcome": "ANSWERED",
            "question_text": "SECRET customer question",  # never a safe field
        }

    def model_dump(self, *, mode: str, include: set[str]) -> dict[str, Any]:
        return {k: v for k, v in self.values.items() if k in include}

    def model_dump_json(self, *, include: set[str]) -> str:
        return json.dumps(self.model_dump(mode="json", include=include))


def _append(audit: SafeLogAudit, *events: _Event) -> None:
    for event in events:
        asyncio.run(audit.append_and_acknowledge(event))  # type: ignore[arg-type]


def test_events_survive_a_restart_and_hold_only_safe_fields(tmp_path: Path) -> None:
    journal = tmp_path / "audit" / "layer4.jsonl"
    _append(SafeLogAudit(journal=journal), _Event(1), _Event(2), _Event(3, "org-b"))
    with journal.open("a", encoding="utf-8") as stream:
        stream.write('{"event_id": "torn')  # a crash mid-write
    restarted = SafeLogAudit(journal=journal)
    assert [item["event_id"] for item in restarted.recent("org-a")] == ["event-2", "event-1"]
    assert [item["event_id"] for item in restarted.recent("org-b")] == ["event-3"]
    assert "SECRET" not in journal.read_text(encoding="utf-8")


def test_the_journal_is_compacted_to_the_ring(tmp_path: Path) -> None:
    journal = tmp_path / "layer4.jsonl"
    audit = SafeLogAudit(capacity=5, journal=journal, journal_max_bytes=600)
    _append(audit, *(_Event(n) for n in range(30)))
    lines = journal.read_text(encoding="utf-8").splitlines()
    assert len(lines) <= 10 and json.loads(lines[-1])["event_id"] == "event-29"
    newest = SafeLogAudit(capacity=5, journal=journal).recent("org-a")[0]
    assert newest["event_id"] == "event-29"


def test_without_a_journal_the_ring_still_works(tmp_path: Path) -> None:
    audit = SafeLogAudit()
    _append(audit, _Event(1))
    assert audit.recent("org-a")[0]["event_id"] == "event-1"
    assert list(tmp_path.iterdir()) == []
