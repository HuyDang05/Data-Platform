from data_platform.layer2_processing.m08_quality_review.domain.critic import CriticFinding


def verify_findings(
    findings: tuple[CriticFinding, ...], targets: set[str], rules: set[str], evidence: set[str]
) -> tuple[CriticFinding, ...]:
    return tuple(item for item in findings if item.validate(targets, rules, evidence))


__all__ = ["verify_findings"]
