import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from data_platform.layer4_access.m01_unified_access.public.v1 import (
    CapabilityStateV1,
    GovernedKnowledgeResponseV1,
    KnowledgeAccessAuditMetadataV1,
    KnowledgeCapabilitySnapshotV1,
    KnowledgeQueryV1,
)

ROOT = Path("specs/l4-m01-unified-access/contracts/examples")


def _example(name: str) -> dict[str, object]:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def test_pinned_scope_bijection_is_runtime_enforced() -> None:
    payload = _example("knowledge-query-v1.json")
    payload["scope_keys"] = ["extra"]
    payload["snapshot_selector"] = {
        "mode": "PINNED",
        "pins": [
            {
                "scope_key": "original",
                "manifest_id": "manifest-1",
                "manifest_version": 1,
                "manifest_checksum": "a" * 64,
            }
        ],
    }
    with pytest.raises(ValidationError, match="exactly match"):
        KnowledgeQueryV1.model_validate(payload)


def test_response_rejects_missing_evidence_reference() -> None:
    payload = _example("governed-knowledge-response-v1.json")
    payload["evidence"] = []
    with pytest.raises(ValidationError, match="reference"):
        GovernedKnowledgeResponseV1.model_validate(payload)


def test_query_limit_counts_utf8_bytes() -> None:
    payload = _example("knowledge-query-v1.json")
    payload["text_query"] = "ộ" * 4097
    payload["query_mode"] = "LEXICAL"
    payload.pop("structured_query", None)
    with pytest.raises(ValidationError, match="UTF-8"):
        KnowledgeQueryV1.model_validate(payload)


def test_duplicate_scopes_are_rejected() -> None:
    payload = _example("knowledge-query-v1.json")
    scope = payload["scope_keys"][0]
    payload["scope_keys"] = [scope, scope]
    with pytest.raises(ValidationError, match="unique"):
        KnowledgeQueryV1.model_validate(payload)


def test_success_status_requires_a_result() -> None:
    payload = _example("governed-knowledge-response-v1.json")
    payload["status"] = "ANSWERED"
    payload["results"] = []
    with pytest.raises(ValidationError, match="requires results"):
        GovernedKnowledgeResponseV1.model_validate(payload)


def test_audit_rejects_undeclared_payload() -> None:
    payload = _example("audit-metadata-v1.json")
    payload["raw_query"] = "secret"
    with pytest.raises(ValidationError, match="Extra inputs"):
        KnowledgeAccessAuditMetadataV1.model_validate(payload)


def test_available_capability_requires_accepted_checkpoint() -> None:
    payload = _example("knowledge-capability-v1.json")
    payload["capabilities"]["VECTOR"] = CapabilityStateV1(
        state="AVAILABLE",
        maturity="DRAFT",
        reason_code="CONTRACT_DRAFT",
    ).model_dump(mode="json")
    with pytest.raises(ValidationError, match="accepted contract"):
        KnowledgeCapabilitySnapshotV1.model_validate(payload)
