"""F003/US3 deterministic tool policy matrix."""

from __future__ import annotations

from uuid import UUID

import pytest

from data_platform.layer1.domain.metadata import (
    AssetType,
    CanonicalCapabilityMetadata,
    McpToolIdentity,
    ToolExecutionPolicy,
    ToolRiskClassification,
    canonicalize_capability_metadata,
)
from data_platform.layer1.domain.tool_policy import (
    F003_DEMO_POLICY_VERSION,
    REASON_CONFLICTING_SAFETY_EVIDENCE,
    REASON_EXPLICIT_DESTRUCTIVE,
    REASON_EXPLICIT_NON_IDEMPOTENT,
    REASON_INTERNAL_DENY,
    REASON_MISSING_SAFETY_ANNOTATION,
    REASON_NOT_ON_READ_ONLY_ALLOWLIST,
    REASON_READ_ONLY_ELIGIBLE,
    InternalToolPolicy,
    ToolPolicyEvaluator,
    ToolPolicyInput,
    internal_tool_policy,
)


def _input(
    name: str,
    *,
    annotations: dict[str, object] | None = None,
    schema: dict[str, object] | None = None,
    policy_version: str = F003_DEMO_POLICY_VERSION,
) -> ToolPolicyInput:
    return ToolPolicyInput(
        canonical_name=name,
        annotations=annotations,
        input_schema=schema if schema is not None else {"type": "object"},
        policy_version=policy_version,
    )


@pytest.mark.unit
def test_explicit_side_effect_and_destructive_tools_require_human_approval() -> None:
    evaluator = ToolPolicyEvaluator()
    created = evaluator.evaluate(
        _input(
            "create_return",
            annotations={"destructiveHint": False, "idempotentHint": False},
        )
    )
    deleted = evaluator.evaluate(
        _input("delete_customer", annotations={"destructiveHint": True})
    )
    assert created.tool_risk is ToolRiskClassification.SIDE_EFFECTING
    assert created.execution_policy is ToolExecutionPolicy.HUMAN_APPROVAL_REQUIRED
    assert REASON_EXPLICIT_NON_IDEMPOTENT in created.reasons
    assert deleted.tool_risk is ToolRiskClassification.SIDE_EFFECTING
    assert deleted.execution_policy is ToolExecutionPolicy.HUMAN_APPROVAL_REQUIRED
    assert REASON_EXPLICIT_DESTRUCTIVE in deleted.reasons


@pytest.mark.unit
def test_missing_or_conflicting_annotations_are_unknown_and_denied() -> None:
    evaluator = ToolPolicyEvaluator()
    missing = evaluator.evaluate(_input("ambiguous_tool"))
    conflicting = evaluator.evaluate(
        _input(
            "search_customer",
            annotations={"readOnlyHint": True, "destructiveHint": True},
        )
    )
    malformed = evaluator.evaluate(
        _input("broken", annotations={"readOnlyHint": "yes"})
    )
    assert missing.tool_risk is ToolRiskClassification.UNKNOWN
    assert missing.execution_policy is ToolExecutionPolicy.DENY_AUTO_INVOKE
    assert REASON_MISSING_SAFETY_ANNOTATION in missing.reasons
    assert conflicting.tool_risk is ToolRiskClassification.UNKNOWN
    assert REASON_CONFLICTING_SAFETY_EVIDENCE in conflicting.reasons
    assert malformed.tool_risk is ToolRiskClassification.UNKNOWN


@pytest.mark.unit
def test_name_and_description_are_not_read_only_evidence() -> None:
    evaluator = ToolPolicyEvaluator()
    named = evaluator.evaluate(_input("search_everything_readonly"))
    described = evaluator.evaluate(_input("get_customer"))
    assert named.tool_risk is ToolRiskClassification.UNKNOWN
    assert described.tool_risk is ToolRiskClassification.UNKNOWN
    assert named.execution_policy is ToolExecutionPolicy.DENY_AUTO_INVOKE


@pytest.mark.unit
def test_read_only_eligibility_requires_hints_schema_and_allowlist() -> None:
    evaluator = ToolPolicyEvaluator()
    eligible = evaluator.evaluate(
        _input("search_customer", annotations={"readOnlyHint": True})
    )
    not_allowlisted = evaluator.evaluate(
        _input("lookup_order", annotations={"readOnlyHint": True})
    )
    assert eligible.tool_risk is ToolRiskClassification.READ_ONLY_CANDIDATE
    assert eligible.execution_policy is ToolExecutionPolicy.READ_ONLY_ALLOWED
    assert REASON_READ_ONLY_ELIGIBLE in eligible.reasons
    assert not_allowlisted.tool_risk is ToolRiskClassification.UNKNOWN
    assert REASON_NOT_ON_READ_ONLY_ALLOWLIST in not_allowlisted.reasons


@pytest.mark.unit
def test_internal_deny_overrides_read_only_hints() -> None:
    evaluator = ToolPolicyEvaluator(
        {
            "deny-v1": InternalToolPolicy(
                version="deny-v1",
                read_only_allowlist=frozenset({"search_customer"}),
                deny_auto_invoke_names=frozenset({"search_customer"}),
            )
        }
    )
    denied = evaluator.evaluate(
        _input(
            "search_customer",
            annotations={"readOnlyHint": True},
            policy_version="deny-v1",
        )
    )
    assert denied.tool_risk is ToolRiskClassification.SIDE_EFFECTING
    assert denied.execution_policy is ToolExecutionPolicy.DENY_AUTO_INVOKE
    assert REASON_INTERNAL_DENY in denied.reasons
    assert internal_tool_policy(F003_DEMO_POLICY_VERSION).read_only_allowlist == frozenset(
        {"search_customer"}
    )


@pytest.mark.unit
def test_tool_policy_fields_are_included_in_jcs_fingerprint() -> None:
    source_id = UUID("33333333-3333-4333-8333-333333333333")
    observation = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=McpToolIdentity("search_customer"),
        display_name="Search customer",
        metadata={
            "annotations": {"readOnlyHint": True},
            "input_schema": {"type": "object"},
        },
        provenance={"policy_version": F003_DEMO_POLICY_VERSION},
    )
    candidate = canonicalize_capability_metadata("synthetic-tenant", source_id, observation)
    mutated = CanonicalCapabilityMetadata(
        asset_type=AssetType.MCP_TOOL,
        identity=McpToolIdentity("search_customer"),
        display_name="Search customer",
        metadata={
            "annotations": {"readOnlyHint": True},
            "input_schema": {"type": "object"},
            "policy_version": "empty-v1",
        },
        provenance={"policy_version": "empty-v1"},
    )
    other = canonicalize_capability_metadata("synthetic-tenant", source_id, mutated)
    assert candidate.metadata.metadata["tool_risk"] == "READ_ONLY_CANDIDATE"
    assert candidate.metadata.metadata["execution_policy"] == "READ_ONLY_ALLOWED"
    assert candidate.fingerprint != other.fingerprint
