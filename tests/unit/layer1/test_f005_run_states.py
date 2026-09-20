"""ClassificationRun stage, fingerprint, mode, and no-VERIFIED rules for F005."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from data_platform.layer1.domain.classification import (
    ClaimVerificationStatus,
    ClassificationMode,
    ClassificationStage,
    ComponentVersionSet,
    classification_input_fingerprint,
    create_classification_run,
)
from data_platform.layer1.domain.operation import (
    OperationType,
    as_legacy_operation,
    classify_asset_request_fingerprint,
)


def _now() -> datetime:
    return datetime(2026, 9, 20, tzinfo=UTC)


def test_create_run_starts_queued_with_mode_and_degraded_flags() -> None:
    run = create_classification_run(
        tenant_id="local-demo",
        source_id=uuid4(),
        asset_id=uuid4(),
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-0001",
        versions=ComponentVersionSet(
            rule_version="rules-f005-v1",
            glossary_version="glossary-f005-v1",
            context_package_id=None,
            context_fingerprint=None,
            prompt_template_version="prompt-classify-f005.v1",
            output_schema_version="classification-output-f005.v1",
            llm_provider_profile=None,
            llm_model_version=None,
        ),
        now=_now(),
    )
    assert run.stage is ClassificationStage.QUEUED
    assert run.mode is ClassificationMode.RULE_ONLY
    assert run.effective_mode is ClassificationMode.RULE_ONLY
    assert run.degraded_execution is False
    assert len(run.input_fingerprint) == 64


def test_verified_is_not_a_claim_status_f005_may_emit() -> None:
    assert "VERIFIED" not in ClaimVerificationStatus.__members__
    assert {status.value for status in ClaimVerificationStatus} == {
        "UNVERIFIED",
        "PROPOSED",
        "BLOCKED",
    }


def test_full_mode_with_llm_skipped_is_degraded_not_full() -> None:
    run = create_classification_run(
        tenant_id="local-demo",
        source_id=uuid4(),
        asset_id=uuid4(),
        asset_version=2,
        mode=ClassificationMode.FULL,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-full-0001",
        versions=ComponentVersionSet(
            rule_version="rules-f005-v1",
            glossary_version="glossary-f005-v1",
            context_package_id=None,
            context_fingerprint=None,
            prompt_template_version="prompt-classify-f005.v1",
            output_schema_version="classification-output-f005.v1",
            llm_provider_profile="llm.disabled.v1",
            llm_model_version=None,
        ),
        now=_now(),
        degraded_execution=True,
        effective_mode=ClassificationMode.RULE_GLOSSARY_CONTEXT,
    )
    assert run.mode is ClassificationMode.FULL
    assert run.effective_mode is ClassificationMode.RULE_GLOSSARY_CONTEXT
    assert run.degraded_execution is True


def test_fingerprints_are_stable_and_change_with_mode() -> None:
    asset_id = uuid4()
    left = classification_input_fingerprint(
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        schema_fingerprint="a" * 64,
        profile_fingerprint="b" * 64,
        glossary_version="glossary-f005-v1",
        context_fingerprint=None,
        rule_version="rules-f005-v1",
        policy_version="classification-policy-f005-v1",
        prompt_template_version="prompt-classify-f005.v1",
        output_schema_version="classification-output-f005.v1",
        llm_model_version=None,
    )
    same = classification_input_fingerprint(
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        schema_fingerprint="a" * 64,
        profile_fingerprint="b" * 64,
        glossary_version="glossary-f005-v1",
        context_fingerprint=None,
        rule_version="rules-f005-v1",
        policy_version="classification-policy-f005-v1",
        prompt_template_version="prompt-classify-f005.v1",
        output_schema_version="classification-output-f005.v1",
        llm_model_version=None,
    )
    other = classification_input_fingerprint(
        asset_id=asset_id,
        asset_version=1,
        mode=ClassificationMode.FULL,
        schema_fingerprint="a" * 64,
        profile_fingerprint="b" * 64,
        glossary_version="glossary-f005-v1",
        context_fingerprint=None,
        rule_version="rules-f005-v1",
        policy_version="classification-policy-f005-v1",
        prompt_template_version="prompt-classify-f005.v1",
        output_schema_version="classification-output-f005.v1",
        llm_model_version=None,
    )
    assert left == same
    assert left != other


def test_classify_asset_request_fingerprint_includes_tenant_asset_mode_policy() -> None:
    asset_id = uuid4()
    first = classify_asset_request_fingerprint(
        tenant_id="local-demo",
        asset_id=asset_id,
        asset_version=1,
        classification_mode="RULE_ONLY",
        policy_version="classification-policy-f005-v1",
        input_fingerprint="c" * 64,
    )
    second = classify_asset_request_fingerprint(
        tenant_id="other-tenant",
        asset_id=asset_id,
        asset_version=1,
        classification_mode="RULE_ONLY",
        policy_version="classification-policy-f005-v1",
        input_fingerprint="c" * 64,
    )
    assert first != second
    assert len(first) == 64


def test_as_legacy_operation_rejects_classify_asset() -> None:
    with pytest.raises(ValueError, match="classify_asset"):
        as_legacy_operation(OperationType.CLASSIFY_ASSET)


def test_stage_transition_rejects_verified_shortcut() -> None:
    run = create_classification_run(
        tenant_id="local-demo",
        source_id=uuid4(),
        asset_id=uuid4(),
        asset_version=1,
        mode=ClassificationMode.RULE_ONLY,
        policy_version="classification-policy-f005-v1",
        initiated_by="local-developer",
        idempotency_key="f005-classify-stage-0001",
        versions=ComponentVersionSet(
            rule_version="rules-f005-v1",
            glossary_version="glossary-f005-v1",
            context_package_id=None,
            context_fingerprint=None,
            prompt_template_version="prompt-classify-f005.v1",
            output_schema_version="classification-output-f005.v1",
            llm_provider_profile=None,
            llm_model_version=None,
        ),
        now=_now(),
    )
    advanced = run.with_stage(ClassificationStage.RULES_RUNNING, now=_now())
    assert advanced.stage is ClassificationStage.RULES_RUNNING
    with pytest.raises(ValueError, match="transition"):
        run.with_stage(ClassificationStage.SUCCEEDED, now=_now())
