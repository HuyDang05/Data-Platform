from dataclasses import replace

import pytest

from data_platform.layer2_processing.m08_quality_review.application.commands.evaluate_artifact_set import (
    evaluate_actual,
)
from data_platform.layer2_processing.m08_quality_review.domain.errors import (
    QualityConfigurationError,
    QualityTechnicalError,
)
from data_platform.layer2_processing.m08_quality_review.domain.quality import (
    GateDecision,
    decide_gate,
)
from data_platform.layer2_processing.m08_quality_review.domain.quality_rules import RULES
from data_platform.layer2_processing.m08_quality_review.domain.results import RuleResult, RuleStatus
from data_platform.layer2_processing.m08_quality_review.domain.rules import (
    Dimension,
    QualityRule,
    WaiverPolicy,
)
from data_platform.layer2_processing.m08_quality_review.domain.scoring import (
    final_content_score,
    score_group,
)

pytestmark = pytest.mark.unit


def _rule(
    *, blocking: bool = False, waiver: WaiverPolicy = WaiverPolicy.AUTHORIZED_REVIEW
) -> QualityRule:
    return QualityRule("QR-X", 1, "a" * 64, Dimension.COMPLETENESS, blocking, waiver)


def _result(status: RuleStatus, **values: object) -> RuleResult:
    return RuleResult("r", "target", _rule(), status, **values)  # type: ignore[arg-type]


def test_ratio_dimension_score_and_group_min_are_deterministic() -> None:
    group = score_group((_result(RuleStatus.PASS, expected_count=4, valid_count=3),))
    assert group.group_score_bp == 7500
    assert final_content_score((9900, 7500, 8800)) == 7500


def test_error_empty_denominator_and_all_na_fail_closed() -> None:
    with pytest.raises(QualityTechnicalError):
        score_group((_result(RuleStatus.ERROR),))
    with pytest.raises(QualityTechnicalError):
        score_group((_result(RuleStatus.PASS, expected_count=0, valid_count=0),))
    with pytest.raises(QualityConfigurationError):
        score_group((_result(RuleStatus.NOT_APPLICABLE, applicability_proof="not-a-vector"),))


def test_gate_order_blocker_then_8000_then_9500_and_prerequisites() -> None:
    failure = replace(
        _result(RuleStatus.FAIL), rule=_rule(blocking=True, waiver=WaiverPolicy.NEVER)
    )
    assert decide_gate(results=(failure,), content_score_bp=9900).decision == GateDecision.FAIL
    passing = _result(RuleStatus.PASS)
    assert decide_gate(results=(passing,), content_score_bp=7999).decision == GateDecision.FAIL
    assert (
        decide_gate(results=(passing,), content_score_bp=9499).decision
        == GateDecision.REVIEW_REQUIRED
    )
    assert decide_gate(results=(passing,), content_score_bp=9500).decision == GateDecision.PASS
    assert (
        decide_gate(results=(passing,), content_score_bp=9900, pending_owner_effects=True).decision
        == GateDecision.REVIEW_REQUIRED
    )


def test_actual_evaluation_requires_complete_evidence_backed_content_rule_set() -> None:
    results = tuple(
        RuleResult(
            f"result-{descriptor.rule_id}",
            "target",
            QualityRule(
                descriptor.rule_id,
                1,
                "a" * 64,
                Dimension.COMPLETENESS,
                True,
                WaiverPolicy.NEVER if descriptor.never_waive else WaiverPolicy.AUTHORIZED_REVIEW,
            ),
            RuleStatus.PASS,
            score_bp=10000,
            evidence_refs=(f"evidence-{descriptor.rule_id}",),
        )
        for descriptor in RULES
        if descriptor.phase == "CONTENT"
    )
    assert evaluate_actual((results,)).gate.decision == GateDecision.PASS
    with pytest.raises(QualityTechnicalError, match="incomplete"):
        evaluate_actual((results[:-1],))
    with pytest.raises(QualityTechnicalError):
        evaluate_actual(
            ((replace(results[0], status=RuleStatus.ERROR, score_bp=None), *results[1:]),)
        )
