"""DRAFT V1 compose request assembled by M01 after M08 PRE authorization."""

from __future__ import annotations

from typing import Annotated, Any, Literal, Self

from pydantic import Field, model_validator

from .common import Sha256, SnapshotBindingV1, StrictContract, Text, VersionedRefV1


class RetrievalPlanRefV1(StrictContract):
    contract: Literal["data-platform.l4.m02.retrieval-plan.v1"]
    schema_version: Literal["1.0"]
    plan_id: Text
    fingerprint: Sha256
    organization_id: Text
    policy: VersionedRefV1
    step_ids: tuple[Text, ...] = Field(default=(), max_length=16)
    planner_status: Literal["PLANNED", "NEEDS_DISAMBIGUATION"] | None = None

    @model_validator(mode="after")
    def unique_steps(self) -> Self:
        if len(set(self.step_ids)) != len(self.step_ids):
            raise ValueError("plan step IDs must be unique")
        return self


class AuthorizedCompositionContextV1(StrictContract):
    principal_id: Text
    organization_id: Text
    purpose_code: Text
    policy: VersionedRefV1
    permitted_scope_keys: tuple[Text, ...] = Field(min_length=1, max_length=4)
    obligation_codes: tuple[Text, ...] = Field(default=(), max_length=32)

    @model_validator(mode="after")
    def unique_values(self) -> Self:
        if len(set(self.permitted_scope_keys)) != len(self.permitted_scope_keys):
            raise ValueError("permitted scopes must be unique")
        if len(set(self.obligation_codes)) != len(self.obligation_codes):
            raise ValueError("obligations must be unique")
        return self


class PlannedBranchOutcomeV1(StrictContract):
    step_id: Text
    ordinal: int = Field(ge=1, le=16)
    modality: Literal["STRUCTURED", "LEXICAL", "DENSE", "HYBRID", "GRAPH", "LINEAGE"]
    necessity: Literal["REQUIRED", "OPTIONAL"]
    on_failure: Literal["FAIL_PLAN", "EMIT_PARTIAL_WARNING"]
    binding_ref: Text
    producer_contract: Literal[
        "data-platform.l4.m03.structured-result.v1",
        "data-platform.l4.m04.semantic-result.v1",
        "data-platform.l4.m05.graph-result.v1",
        "data-platform.l4.m06.metadata-lineage-result.v1",
    ]
    producer_schema_version: Literal["1.0"]
    producer_contract_checksum: Sha256
    status: Annotated[str, Field(min_length=1, max_length=128)]
    safe_code: Annotated[str, Field(max_length=128)] | None = None
    result: dict[str, Any] | None


class ComposeEvidenceRequestV1(StrictContract):
    contract: Literal["data-platform.l4.m07.compose-request.v1"] = (
        "data-platform.l4.m07.compose-request.v1"
    )
    schema_version: Literal["1.0"] = "1.0"
    request_id: Text
    correlation_id: Text
    plan: RetrievalPlanRefV1
    authorization: AuthorizedCompositionContextV1
    bindings: tuple[SnapshotBindingV1, ...] = Field(min_length=1, max_length=4)
    branch_outcomes: tuple[PlannedBranchOutcomeV1, ...] = Field(default=(), max_length=16)
    rule_profile: VersionedRefV1
    template_profile: VersionedRefV1
    remaining_deadline_ms: int = Field(ge=1)

    @model_validator(mode="after")
    def coherent_authority_and_plan(self) -> Self:
        if self.plan.organization_id != self.authorization.organization_id:
            raise ValueError("plan and authorization organization mismatch")
        if self.plan.policy != self.authorization.policy:
            raise ValueError("plan and authorization policy mismatch")
        refs = [item.binding_ref for item in self.bindings]
        scopes = [item.scope_key for item in self.bindings]
        if len(set(refs)) != len(refs) or len(set(scopes)) != len(scopes):
            raise ValueError("binding references and scopes must be unique")
        allowed_scopes = set(self.authorization.permitted_scope_keys)
        for binding in self.bindings:
            if binding.organization_id != self.authorization.organization_id:
                raise ValueError("binding organization mismatch")
            if binding.scope_key not in allowed_scopes:
                raise ValueError("binding scope is not authorized")
        outcomes = [item.step_id for item in self.branch_outcomes]
        if len(set(outcomes)) != len(outcomes):
            raise ValueError("at most one outcome is allowed per planned step")
        if not set(outcomes).issubset(set(self.plan.step_ids)):
            raise ValueError("outcome is not part of the accepted plan")
        known_bindings = set(refs)
        if any(item.binding_ref not in known_bindings for item in self.branch_outcomes):
            raise ValueError("outcome binding is not accepted")
        return self


__all__ = [
    "AuthorizedCompositionContextV1",
    "ComposeEvidenceRequestV1",
    "PlannedBranchOutcomeV1",
    "RetrievalPlanRefV1",
]
