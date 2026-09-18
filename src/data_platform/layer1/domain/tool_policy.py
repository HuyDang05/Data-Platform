"""Deterministic MCP tool risk and execution-policy evaluation."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from data_platform.layer1.domain.metadata import (
    ToolExecutionPolicy,
    ToolRiskClassification,
)

F003_DEMO_POLICY_VERSION = "f003-demo-v1"
REASON_MALFORMED_ANNOTATION = "MALFORMED_ANNOTATION"
REASON_MISSING_SAFETY_ANNOTATION = "MISSING_SAFETY_ANNOTATION"
REASON_CONFLICTING_SAFETY_EVIDENCE = "CONFLICTING_SAFETY_EVIDENCE"
REASON_EXPLICIT_DESTRUCTIVE = "EXPLICIT_DESTRUCTIVE"
REASON_EXPLICIT_NON_READ_ONLY = "EXPLICIT_NON_READ_ONLY"
REASON_EXPLICIT_NON_IDEMPOTENT = "EXPLICIT_NON_IDEMPOTENT"
REASON_INVALID_INPUT_SCHEMA = "INVALID_INPUT_SCHEMA"
REASON_INTERNAL_DENY = "INTERNAL_DENY"
REASON_NOT_ON_READ_ONLY_ALLOWLIST = "NOT_ON_READ_ONLY_ALLOWLIST"
REASON_READ_ONLY_ELIGIBLE = "READ_ONLY_ELIGIBLE"

ALLOWED_TOOL_POLICY_COMBINATIONS = frozenset(
    {
        (ToolRiskClassification.READ_ONLY_CANDIDATE, ToolExecutionPolicy.READ_ONLY_ALLOWED),
        (ToolRiskClassification.SIDE_EFFECTING, ToolExecutionPolicy.HUMAN_APPROVAL_REQUIRED),
        (ToolRiskClassification.SIDE_EFFECTING, ToolExecutionPolicy.DENY_AUTO_INVOKE),
        (ToolRiskClassification.UNKNOWN, ToolExecutionPolicy.DENY_AUTO_INVOKE),
    }
)


@dataclass(frozen=True, slots=True)
class InternalToolPolicy:
    version: str
    read_only_allowlist: frozenset[str]
    deny_auto_invoke_names: frozenset[str] = frozenset()


def internal_tool_policy(version: str) -> InternalToolPolicy:
    if version == F003_DEMO_POLICY_VERSION:
        return InternalToolPolicy(
            version=version,
            read_only_allowlist=frozenset({"search_customer"}),
        )
    return InternalToolPolicy(version=version, read_only_allowlist=frozenset())


@dataclass(frozen=True, slots=True)
class ToolPolicyInput:
    canonical_name: str
    annotations: Mapping[str, object] | None
    input_schema: Mapping[str, object] | None
    policy_version: str


@dataclass(frozen=True, slots=True)
class ToolPolicyDecision:
    tool_risk: ToolRiskClassification
    execution_policy: ToolExecutionPolicy
    policy_version: str
    reasons: tuple[str, ...]

    def __post_init__(self) -> None:
        if (self.tool_risk, self.execution_policy) not in ALLOWED_TOOL_POLICY_COMBINATIONS:
            raise ValueError("tool risk and execution policy combination is not allowed")


class ToolPolicyEvaluator:
    """Classify tools from validated hints, schema, and versioned internal policy."""

    def __init__(self, policies: Mapping[str, InternalToolPolicy] | None = None) -> None:
        self._policies = dict(policies or {})

    def evaluate(self, payload: ToolPolicyInput) -> ToolPolicyDecision:
        policy = self._policies.get(payload.policy_version) or internal_tool_policy(
            payload.policy_version
        )
        try:
            read_only = _bool_hint(payload.annotations, "readOnlyHint")
            destructive = _bool_hint(payload.annotations, "destructiveHint")
            idempotent = _bool_hint(payload.annotations, "idempotentHint")
        except ValueError:
            return _unknown(policy.version, REASON_MALFORMED_ANNOTATION)

        if payload.canonical_name in policy.deny_auto_invoke_names:
            return ToolPolicyDecision(
                ToolRiskClassification.SIDE_EFFECTING,
                ToolExecutionPolicy.DENY_AUTO_INVOKE,
                policy.version,
                (REASON_INTERNAL_DENY,),
            )

        if read_only is True and (destructive is True or idempotent is False):
            return _unknown(policy.version, REASON_CONFLICTING_SAFETY_EVIDENCE)

        if destructive is True:
            return _side_effecting(policy.version, REASON_EXPLICIT_DESTRUCTIVE)
        if read_only is False:
            return _side_effecting(policy.version, REASON_EXPLICIT_NON_READ_ONLY)
        if idempotent is False:
            return _side_effecting(policy.version, REASON_EXPLICIT_NON_IDEMPOTENT)

        if read_only is not True:
            return _unknown(policy.version, REASON_MISSING_SAFETY_ANNOTATION)
        if not _object_schema(payload.input_schema):
            return _unknown(policy.version, REASON_INVALID_INPUT_SCHEMA)
        if payload.canonical_name not in policy.read_only_allowlist:
            return _unknown(policy.version, REASON_NOT_ON_READ_ONLY_ALLOWLIST)
        return ToolPolicyDecision(
            ToolRiskClassification.READ_ONLY_CANDIDATE,
            ToolExecutionPolicy.READ_ONLY_ALLOWED,
            policy.version,
            (REASON_READ_ONLY_ELIGIBLE,),
        )


def _bool_hint(annotations: Mapping[str, object] | None, key: str) -> bool | None:
    if annotations is None or key not in annotations:
        return None
    value = annotations[key]
    if not isinstance(value, bool):
        raise ValueError("annotation hint must be boolean")
    return value


def _object_schema(schema: Mapping[str, object] | None) -> bool:
    if not isinstance(schema, Mapping):
        return False
    schema_type = schema.get("type")
    return schema_type is None or schema_type == "object"


def _unknown(version: str, reason: str) -> ToolPolicyDecision:
    return ToolPolicyDecision(
        ToolRiskClassification.UNKNOWN,
        ToolExecutionPolicy.DENY_AUTO_INVOKE,
        version,
        (reason,),
    )


def _side_effecting(version: str, reason: str) -> ToolPolicyDecision:
    return ToolPolicyDecision(
        ToolRiskClassification.SIDE_EFFECTING,
        ToolExecutionPolicy.HUMAN_APPROVAL_REQUIRED,
        version,
        (reason,),
    )


def apply_mcp_tool_policy(metadata: object) -> object:
    """Stamp MCP tool observations with a deterministic policy decision."""

    from dataclasses import replace

    from data_platform.layer1.domain.metadata import (
        AssetType,
        CanonicalCapabilityMetadata,
        McpToolIdentity,
    )

    if not isinstance(metadata, CanonicalCapabilityMetadata):
        return metadata
    if metadata.asset_type is not AssetType.MCP_TOOL:
        return metadata
    identity = metadata.identity
    if not isinstance(identity, McpToolIdentity):
        return metadata
    annotations = metadata.metadata.get("annotations")
    schema = metadata.metadata.get("input_schema")
    version = str(
        metadata.metadata.get("policy_version")
        or metadata.provenance.get("policy_version")
        or F003_DEMO_POLICY_VERSION
    )
    decision = ToolPolicyEvaluator().evaluate(
        ToolPolicyInput(
            canonical_name=identity.canonical_name,
            annotations=annotations if isinstance(annotations, Mapping) else None,
            input_schema=schema if isinstance(schema, Mapping) else None,
            policy_version=version,
        )
    )
    stamped = dict(metadata.metadata)
    stamped["tool_risk"] = decision.tool_risk.value
    stamped["execution_policy"] = decision.execution_policy.value
    stamped["policy_version"] = decision.policy_version
    stamped["policy_reasons"] = list(decision.reasons)
    return replace(metadata, metadata=stamped)
