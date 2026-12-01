"""L4-M06 over the public L3-M04 head/lineage contracts (scripted producers, real facade)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from data_platform.layer3_storage.m04_metadata_lineage.public.v1.head import (
    HeadReadRequestV1,
    HeadReadResultV1,
)
from data_platform.layer3_storage.m04_metadata_lineage.public.v1.lineage import (
    LineageEdgeV1,
    LineageNodeV1,
    LineageReadRequestV1,
    LineageReadResultV1,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.composition import (
    build_metadata_lineage_retriever,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.infrastructure import (
    L3M04LineageReader,
    L3M04SnapshotAuthority,
)
from data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1 import (
    MetadataLineageExecutionV1,
    SnapshotAuthorityRequestV1,
)

pytestmark = pytest.mark.integration
EXAMPLES = Path("specs/l4-m06-metadata-lineage-retriever/contracts/examples")
ORG, SCOPE = "org-a", "run-lineage-1"
MANIFEST_SHA, RECEIPT_SHA, ARTIFACT_SHA = "c" * 64, "d" * 64, "f" * 64
HEAD_TOKEN = "-".join(("head", "token", "v2"))


def _example(name: str) -> dict[str, Any]:
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


def _head(status: str = "CURRENT", **overrides: Any) -> HeadReadResultV1:
    values: dict[str, Any] = {
        "organization_id": ORG,
        "scope_key": SCOPE,
        "status": status,
    }
    if status == "CURRENT":
        values.update(
            manifest_id="manifest-v2",
            manifest_version=2,
            manifest_checksum=MANIFEST_SHA,
            receipt_id="receipt-v2",
            receipt_checksum=RECEIPT_SHA,
            head_token=HEAD_TOKEN,
            store_projection_versions={"L3-M01": 1, "L3-M02": 1},
        )
    values.update(overrides)
    return HeadReadResultV1(**values)


class _Heads:
    def __init__(self, *results: HeadReadResultV1 | Exception) -> None:
        self.results = list(results)
        self.requests: list[HeadReadRequestV1] = []

    def __call__(self, request: HeadReadRequestV1) -> HeadReadResultV1:
        self.requests.append(request)
        result = self.results.pop(0) if len(self.results) > 1 else self.results[0]
        if isinstance(result, Exception):
            raise result
        return result


def _authority_request(operation: str = "RESOLVE_CURRENT", **intent: Any) -> Any:
    payload = _example("current-authority-request-v1.json")
    payload["authorization"]["organization_id"] = ORG
    payload["operation"] = operation
    payload["capability"]["supported_operations"] = ["RESOLVE_CURRENT", "REVALIDATE"]
    if intent:
        payload["intent"] = intent
    return SnapshotAuthorityRequestV1.model_validate(payload)


def test_current_head_becomes_a_receipt_attested_binding_with_projection_versions() -> None:
    heads = _Heads(_head())
    facade = build_metadata_lineage_retriever(
        authority_enabled=True, snapshot_authority=L3M04SnapshotAuthority(heads)
    )
    result = facade.authority(_authority_request())
    assert result.status == "SUCCEEDED" and result.safe_error is None
    binding = result.binding
    assert binding is not None
    assert binding.manifest_checksum == MANIFEST_SHA and binding.receipt_id == "receipt-v2"
    assert binding.store_projection_versions == {"L3-M01": 1, "L3-M02": 1}
    assert binding.attestation_ref == "l3-m04-receipt:receipt-v2"
    # The store purpose is the reviewed L3-M04 purpose, never the Layer 4 purpose.
    assert heads.requests[0].purpose_code == "ANALYTICS_READ"
    assert heads.requests[0].principal_id == "support-1"


@pytest.mark.parametrize(
    ("head", "status"),
    [
        (_head("NOT_FOUND"), "NOT_FOUND"),
        (_head("REVOKED", safe_error_code="MANIFEST_REVOKED"), "REVOKED"),
        (_head("NOT_READY", safe_error_code="STORE_PROJECTION_DIVERGED:L3-M01"), "NOT_READY"),
        (_head(store_projection_versions={}), "NOT_READY"),
    ],
)
def test_unservable_heads_fail_closed(head: HeadReadResultV1, status: str) -> None:
    facade = build_metadata_lineage_retriever(
        authority_enabled=True, snapshot_authority=L3M04SnapshotAuthority(_Heads(head))
    )
    result = facade.authority(_authority_request())
    assert result.status == status and result.binding is None and result.safe_error is not None


def test_producer_failure_and_denial_are_concealed() -> None:
    class Denied(Exception):
        code = "L3-M04-DENIED"

    for error, status in ((ConnectionError("db down"), "STORE_UNAVAILABLE"), (Denied(), "DENIED")):
        facade = build_metadata_lineage_retriever(
            authority_enabled=True, snapshot_authority=L3M04SnapshotAuthority(_Heads(error))
        )
        result = facade.authority(_authority_request())
        assert result.status == status
        assert result.safe_error is not None and "db down" not in result.model_dump_json()


def test_revalidation_detects_a_moved_head_and_confirms_an_unchanged_one() -> None:
    heads = _Heads(_head())
    facade = build_metadata_lineage_retriever(
        authority_enabled=True,
        revalidation_enabled=True,
        snapshot_authority=L3M04SnapshotAuthority(heads),
    )
    resolved = facade.authority(_authority_request())
    assert resolved.binding is not None
    intent = {"mode": "REVALIDATE", "binding": resolved.binding.model_dump()}
    same = facade.authority(_authority_request("REVALIDATE", **intent))
    assert same.status == "STILL_ELIGIBLE"
    assert heads.requests[-1].expected_head_token == HEAD_TOKEN

    heads.results = [_head("NOT_READY", safe_error_code="HEAD_TOKEN_MISMATCH")]
    moved = facade.authority(_authority_request("REVALIDATE", **intent))
    assert moved.status == "RETRY_WHOLE_REQUEST" and moved.binding is None

    heads.results = [_head(store_projection_versions={"L3-M01": 2})]
    reprojected = facade.authority(_authority_request("REVALIDATE", **intent))
    assert reprojected.status == "RETRY_WHOLE_REQUEST"


def test_older_pin_is_not_served_from_the_current_manifest() -> None:
    authority = L3M04SnapshotAuthority(_Heads(_head()))
    from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.bindings import (
        PinnedIntent,
    )
    from data_platform.layer4_access.m06_metadata_lineage_retriever.domain.values import (
        AuthorizedContext,
        ExecutionBudget,
        VersionRef,
    )

    context = AuthorizedContext("p", ORG, "case", VersionRef("pol", 1, "a" * 64), (SCOPE,))
    budget = ExecutionBudget(1000, 500)
    older = PinnedIntent(ORG, SCOPE, "manifest-v1", 1, "e" * 64, "audit", "perm")
    assert authority.verify_pinned(context, older, budget).status == "NOT_READY"
    tampered = PinnedIntent(ORG, SCOPE, "manifest-v2", 2, "e" * 64, "audit", "perm")
    assert authority.verify_pinned(context, tampered, budget).status == "CHECKSUM_MISMATCH"
    exact = PinnedIntent(ORG, SCOPE, "manifest-v2", 2, MANIFEST_SHA, "audit", "perm")
    outcome = authority.verify_pinned(context, exact, budget)
    assert outcome.status == "SUCCEEDED" and outcome.binding is not None
    assert str(outcome.binding.selector_mode) == "PINNED_MANIFEST"


ANCHOR = "l2-artifact:artifact-pdf-1@1"
MANIFEST_NODE = "m08-manifest:manifest-v2@2"


def _edge(kind: str, source: str, target: str, **values: Any) -> LineageEdgeV1:
    return LineageEdgeV1(
        edge_id=f"{kind}:{source}:{target}",
        kind=kind,
        from_id=source,
        to_id=target,
        checksum="9" * 64,
        state=values.get("state", "VERIFIED"),
        required=values.get("required", True),
        missing_reason=values.get("missing_reason"),
    )


def _node(kind: str, public_id: str, checksum: str, state: str = "VERIFIED") -> LineageNodeV1:
    return LineageNodeV1(kind=kind, public_id=public_id, version=1, checksum=checksum, state=state)


def _lineage(
    *,
    source_state: str = "VERIFIED",
    artifact_sha: str = ARTIFACT_SHA,
    manifest: str = MANIFEST_NODE,
) -> LineageReadResultV1:
    return LineageReadResultV1(
        organization_id=ORG,
        correlation_id="c",
        status="OK",
        completeness="COMPLETE",
        nodes=(
            _node("ARTIFACT", ANCHOR, artifact_sha),
            LineageNodeV1(
                kind="MANIFEST", public_id=manifest, version=2, checksum=MANIFEST_SHA,
                state="VERIFIED",
            ),
            _node("SOURCE_REFERENCE", "source:src-1", "5" * 64, source_state),
            _node("EVIDENCE", "evidence:ev-1", "6" * 64),
        ),
        edges=(
            _edge("GOVERNED_BY_MANIFEST", ANCHOR, manifest),
            _edge("SOURCED_FROM", ANCHOR, "source:src-1"),
            _edge("SUPPORTED_BY", ANCHOR, "evidence:ev-1", required=False),
            _edge("MATERIALIZED_FROM", "l3:L3-M01:NORMALIZED_RECORDS:artifact-pdf-1@1", ANCHOR),
            # An edge of another manifest that governs the same artifact must not count.
            _edge("GOVERNED_BY_MANIFEST", ANCHOR, "m08-manifest:other@1"),
        ),
        missing_links=(),
    )  # fmt: skip


def _execution(claim: str = "MONGO_RECORD") -> MetadataLineageExecutionV1:
    payload = _example("pdf-lineage-execution-v1.json")
    payload["directive"]["claim_kind"] = claim
    payload["directive"]["reference"]["kind"] = "RECORD"
    payload["capability"]["supported_anchor_kinds"] = ["RECORD", "CITATION"]
    payload["filter_proofs"].append(
        {
            "dimension": "SCOPE",
            "state": "SUPPORTED_PRE_READ",
            "producer_ref": payload["capability"]["producer_ref"],
        }
    )
    return MetadataLineageExecutionV1.model_validate(payload)


class _Lineage:
    def __init__(self, result: LineageReadResultV1) -> None:
        self.result = result
        self.requests: list[LineageReadRequestV1] = []

    def __call__(self, request: LineageReadRequestV1) -> LineageReadResultV1:
        self.requests.append(request)
        return self.result


def _trace(result: LineageReadResultV1, claim: str = "MONGO_RECORD") -> Any:
    reader = _Lineage(result)
    facade = build_metadata_lineage_retriever(
        lineage_enabled=True, lineage=L3M04LineageReader(reader)
    )
    return facade.execute(_execution(claim)), reader


def test_record_lineage_is_complete_when_artifact_membership_and_source_are_verified() -> None:
    result, reader = _trace(_lineage())
    assert result.status == "SUCCEEDED_COMPLETE", result.safe_error
    (chain,) = result.chains
    assert chain.completeness == "COMPLETE" and chain.m07_instruction == "USE_COMPLETE_SUPPORT"
    kinds = sorted(edge.kind for edge in chain.edges)
    assert kinds == ["GOVERNED_BY_MANIFEST", "MATERIALIZED_FROM", "SOURCED_FROM", "SUPPORTED_BY"]
    assert {node.reference.public_id for node in chain.nodes} >= {ANCHOR, MANIFEST_NODE}
    request = reader.requests[0]
    assert request.anchor_id == ANCHOR and request.direction == "BOTH"
    assert request.purpose_code == "ANALYTICS_READ"
    assert request.selector.manifest_checksum == MANIFEST_SHA


def test_unresolved_source_provider_makes_the_trace_partial_not_complete() -> None:
    result, _ = _trace(_lineage(source_state="PARTIAL"))
    assert result.status == "SUCCEEDED_PARTIAL"
    (chain,) = result.chains
    assert chain.completeness == "MISSING"  # SOURCE_REFERENCE is mandatory for a Mongo record
    assert "SOURCE_REFERENCE" in chain.missing_link_codes
    assert chain.m07_instruction == "DO_NOT_SUPPORT_ASSERTION"


def test_artifact_outside_the_bound_manifest_or_with_another_checksum_is_rejected() -> None:
    outside, _ = _trace(_lineage(manifest="m08-manifest:other@1"))
    assert outside.status == "SNAPSHOT_MISMATCH" and not outside.chains
    tampered, _ = _trace(_lineage(artifact_sha="0" * 64))
    assert tampered.status == "CHECKSUM_MISMATCH" and not tampered.chains


def test_pdf_citation_without_a_locator_never_claims_complete_support() -> None:
    result, _ = _trace(_lineage(), claim="PDF_CITATION")
    (chain,) = result.chains
    assert chain.completeness == "MISSING" and "LOCATOR" in chain.missing_link_codes
