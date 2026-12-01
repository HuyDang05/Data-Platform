import pytest

from data_platform.layer2_processing.m08_quality_review.domain.quality_rules import (
    CONTENT_RULE_IDS,
    RECEIPT_RULE_IDS,
    RULE_IDS,
    RULES,
)
from data_platform.layer2_processing.m08_quality_review.domain.rules import (
    Dimension,
    QualityRule,
    RuleBundle,
    WaiverPolicy,
)

pytestmark = pytest.mark.unit


def test_qr_registry_has_exact_ids_phases_evidence_and_never_waive_policy() -> None:
    assert tuple(RULE_IDS) == tuple(f"QR-{index:03d}" for index in range(1, 17))
    assert len(CONTENT_RULE_IDS) == 15
    assert {"QR-016"} == RECEIPT_RULE_IDS
    assert all(item.evidence_roles for item in RULES)
    assert {item.rule_id for item in RULES if item.never_waive} >= {"QR-001", "QR-016"}


def test_rule_bundle_is_nonempty_and_identity_unique() -> None:
    rule = QualityRule("QR-001", 1, "a" * 64, Dimension.VALIDITY_SCHEMA, True, WaiverPolicy.NEVER)
    with pytest.raises(ValueError):
        RuleBundle("bundle", 1, "b" * 64, ())
    with pytest.raises(ValueError):
        RuleBundle("bundle", 1, "b" * 64, (rule, rule))
